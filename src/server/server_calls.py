from openai import OpenAI
import openai  # Add this for AsyncOpenAI
import os
import io  # Add this import for BytesIO
import tempfile  # Add this import for temporary files
import asyncio  # Add for async operations
from collections import deque
import json
from src.common.utils import dict_list_to_space_separated_str, convert_json_to_dict
from src.server.audio_utils import pcm_to_wav_bytes

# Setup colored logging
try:
    from src.common.colored_logging import get_colored_logger
except ImportError:
    import logging
    def get_colored_logger(name, level=None):
        return logging.getLogger(name)

logger = get_colored_logger(__name__)

# Initialize both sync and async OpenAI clients for optimized performance
try:
    client = OpenAI(
        max_retries=3,
        timeout=30.0,  # Reduced timeout for faster failure detection
    )
    # Add async client for better performance
    async_client = None  # Will be initialized when needed
except Exception as e:
    print(f"OpenAI client not initialized: {e}")
    client = None
    async_client = None

# Connection pool settings for better performance
OPENAI_MAX_RETRIES = 3
OPENAI_TIMEOUT = 30  # Reduced from default 60s
OPENAI_MAX_CONNECTIONS = 10  # Connection pool size

# def call_moderation_client(model_name, prompt: str) -> str:
#     print(prompt)
#     response = client.moderations.create(
#         model=model_name,
#         input=prompt,
#     )   
#     print(response)
#     return response

# ----- Optimized async function to call models with better performance -----
async def call_model_with_prompt_async(model_name: str, prompt: str, user: str, max_tokens: int = None) -> str:
    """
    Async version with performance optimizations for faster API calls.
    """
    global async_client
    
    try:
        # Initialize async client if not already done
        if async_client is None:
            async_client = openai.AsyncOpenAI(
                max_retries=OPENAI_MAX_RETRIES,
                timeout=OPENAI_TIMEOUT,
            )
        
        # Use optimized parameters for faster responses
        request_params = {
            "model": model_name,
            "user": user,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.2,
            "stream": False,  # Disable streaming for simple calls to reduce overhead
        }
        
        # Add max_tokens if specified (helps reduce response time)
        if max_tokens:
            request_params["max_tokens"] = max_tokens
        
        response = await async_client.chat.completions.create(**request_params)
        result = response.choices[0].message.content.strip()
        logger.debug(f"✅ Async API call completed in model: {model_name}")
        return result
        
    except Exception as e:
        logger.error(f"Error in async API call: {e}")
        return '{\n  "can_answer": "false",\n  "answer": "reject",\n  "confidence_score": 1\n}'

# ----- Shared function to call GPT-4o -----
def call_model_with_prompt(model_name, prompt: str, user) -> str:
    # return '{\n  "can_answer": "true",\n  "answer": "accept",\n  "confidence_score": 1\n}'
    try:
        response = client.chat.completions.create(
            model=model_name,
            user=user,
            messages=[
                {"role": "user", "content": prompt}
            ],
            temperature=0.2
        )
        print(response.choices[0].message.content.strip())
        return response.choices[0].message.content.strip()
    except Exception as e:
        print(f"Error calling GPT-4o: {e}")
        return '{\n  "can_answer": "false",\n  "answer": "reject",\n  "confidence_score": 1\n}'
 


class LLMCall():
    """
    Optimized LLM client with async support and faster response times.
    """
    def __init__(self, model_name="gpt-4o-mini", system_message='', temperature=0.2, memory=True, user=None, max_memory_length=20):
        # Use faster model by default (gpt-4o-mini instead of gpt-4.1-mini-2025-04-14)
        self.model_name = model_name
        self.temperature = temperature
        self.memory = memory
        self.user = user
        self.max_memory_length = max_memory_length
        
        if system_message == '':
            print("No system message provided, quitting")
            quit()
        self.system_message = {"role": "system", "content": system_message}

        if self.memory:
            self.mem_messages = deque()
            self.mem_messages.append(self.system_message)
        else:
            self.mem_messages = None

    def _trim_memory(self):
        """
        Trim memory to keep conversation within max_memory_length.
        Always preserves the system message (first message) and removes older messages.
        """
        if self.mem_messages is None or len(self.mem_messages) <= self.max_memory_length:
            return
        
        # Calculate how many messages to remove (excluding system message)
        messages_to_remove = len(self.mem_messages) - self.max_memory_length
        
        # Convert to list, keep system message (index 0) and recent messages
        messages_list = list(self.mem_messages)
        system_msg = messages_list[0]  # Always keep system message
        recent_messages = messages_list[1 + messages_to_remove:]  # Keep recent messages
        
        # Rebuild the deque with system message + recent messages
        self.mem_messages = deque()
        self.mem_messages.append(system_msg)
        self.mem_messages.extend(recent_messages)
        
        logger.info(f"🧠 Trimmed conversation memory: removed {messages_to_remove} old messages, keeping {len(self.mem_messages)} messages")

    async def call_async(self, user_message: str, max_tokens: int = None) -> str:
        """
        Async version of call method for better performance.
        
        :param user_message: The message from the user.
        :param max_tokens: Optional limit on response tokens for faster generation.
        :return: The response from the LLM.
        """
        if self.mem_messages is not None:
            # Add user message
            self.mem_messages.append({"role": "user", "content": user_message})
            
            # Trim memory if needed (before making API call to stay within limits)
            self._trim_memory()
            
            # Make async API call with current messages
            response = await call_model_with_prompt_async(
                self.model_name, 
                dict_list_to_space_separated_str(list(self.mem_messages)), 
                self.user.device_name if self.user else "default",
                max_tokens=max_tokens
            )
            
            # Add assistant response to memory
            self.mem_messages.append({"role": "assistant", "content": response})
            
            # Trim again if needed (after adding response)
            self._trim_memory()
        else:
            # No memory mode - just system message + current user message
            prompt = [self.system_message, {"role": "user", "content": user_message}]
            response = await call_model_with_prompt_async(
                self.model_name, 
                dict_list_to_space_separated_str(prompt), 
                self.user.device_name if self.user else "default",
                max_tokens=max_tokens
            )
        
        return response

    def call(self, user_message: str) -> str:
        """
        Calls the LLM with the provided user message and returns the response.
        
        :param user_message: The message from the user.
        :return: The response from the LLM.
        can be used for initial call as well as subsequent calls with memory.
        """
        if self.mem_messages is not None:
            # Add user message
            self.mem_messages.append({"role": "user", "content": user_message})
            
            # Trim memory if needed (before making API call to stay within limits)
            self._trim_memory()
            
            # Make API call with current messages - use optimized timeout
            response = call_model_with_prompt(self.model_name, dict_list_to_space_separated_str(list(self.mem_messages)), \
                                              self.user.device_name if self.user else "default")
            
            # Add assistant response to memory
            self.mem_messages.append({"role": "assistant", "content": response})
            
            # Trim again if needed (after adding response)
            self._trim_memory()
        else:
            # No memory mode - just system message + current user message
            prompt = [self.system_message, {"role": "user", "content": user_message}]
            response = call_model_with_prompt(self.model_name, dict_list_to_space_separated_str(prompt), 
                                            self.user.device_name if self.user else "default")
        
        return response

    def get_memory_stats(self) -> dict:
        """
        Get statistics about the current memory state.
        
        :return: Dictionary with memory statistics
        """
        if self.mem_messages is None:
            return {"memory_enabled": False, "total_messages": 0, "max_length": self.max_memory_length}
        
        return {
            "memory_enabled": True,
            "total_messages": len(self.mem_messages),
            "max_length": self.max_memory_length,
            "system_message_present": len(self.mem_messages) > 0 and self.mem_messages[0].get("role") == "system",
            "conversation_turns": (len(self.mem_messages) - 1) // 2 if len(self.mem_messages) > 1 else 0
        }


def call_whisper_client(audio_file_path, model_name="whisper-1", language=None):
    """
    Calls the Whisper client to transcribe the audio data with optimizations for speed.
    
    :param audio_file_path: Path to the temporary file containing audio data in WAV format.
    :param model_name: The name of the Whisper model to use (whisper-1 is faster than gpt-4o-mini-transcribe).
    :param language: Optional language code for transcription (e.g., 'en', 'es', 'fr'). None for auto-detect.
    :return: The transcription of the audio.
    """
    try:
        if client is None:
            logger.warning("OpenAI client not available, returning mock transcription")
            return "Mock transcription - OpenAI client not configured"
        
        # Open the temporary file for transcription
        # Note: audio_file_path should already be in WAV format from pcm_to_wav_bytes conversion
        with open(audio_file_path, 'rb') as audio_file_handle:
            # Prepare transcription call parameters with optimizations
            transcription_kwargs = {
                "model": model_name,
                "file": audio_file_handle,
                "response_format": "text",  # Faster than JSON format
                "temperature": 0.0,  # Lower temperature for faster, more deterministic results
            }
            
            # Add language parameter if specified (speeds up processing)
            if language:
                transcription_kwargs["language"] = language
                logger.info(f"Using language setting: {language}")
            
            response = client.audio.transcriptions.create(**transcription_kwargs)
            logger.info(f"Whisper transcription successful: {len(str(response))} characters")
            
            # TODO: Language detection validation
            # from langdetect import detect
            # detected_language = detect(response)
            # if language and detected_language != language:
            #     logger.warning(f"Expected language {language}, detected {detected_language}")

        return response
    except Exception as e:
        logger.error(f"Error calling Whisper client: {e}")
        return "Error in transcription"

async def call_whisper_client_async(audio_file_path, model_name="whisper-1", language=None):
    """
    Async version of Whisper client for better performance in concurrent scenarios.
    """
    global async_client
    
    try:
        if async_client is None:
            async_client = openai.AsyncOpenAI(
                max_retries=OPENAI_MAX_RETRIES,
                timeout=OPENAI_TIMEOUT,
            )
        
        # Open the temporary file for transcription
        with open(audio_file_path, 'rb') as audio_file_handle:
            # Prepare transcription call parameters with optimizations
            transcription_kwargs = {
                "model": model_name,
                "file": audio_file_handle,
                "response_format": "text",  # Faster than JSON format
                "temperature": 0.0,  # Lower temperature for faster, more deterministic results
            }
            
            # Add language parameter if specified (speeds up processing)
            if language:
                transcription_kwargs["language"] = language
                logger.debug(f"Using language setting: {language}")
            
            response = await async_client.audio.transcriptions.create(**transcription_kwargs)
            logger.debug(f"Async Whisper transcription successful: {len(str(response))} characters")

        return response
    except Exception as e:
        logger.error(f"Error in async Whisper call: {e}")
        return "Error in transcription"


def call_model_with_prompt_simple(prompt: str, model_name: str = "gpt-4.1-mini-2025-04-14", user: str = "default") -> str:
    """
    Simple function to call LLM with a prompt. Used for input validation.
    
    :param prompt: The prompt to send to the model
    :param model_name: The model to use
    :param user: User identifier for tracking
    :return: The model's response
    """
    try:
        if client is None:
            logger.warning("OpenAI client not available, returning safe fallback")
            return '{"can_answer": "false", "answer": "reject", "confidence_score": 1.0}'
        
        response = client.chat.completions.create(
            model=model_name,
            user=user,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2,
            max_tokens=150  # Limit tokens for validation responses
        )
        
        result = response.choices[0].message.content.strip()
        logger.debug(f"LLM validation response: {result}")
        return result
        
    except Exception as e:
        logger.error(f"Error calling LLM for validation: {e}")
        # Return safe fallback - reject when in doubt
        return '{"can_answer": "false", "answer": "reject", "confidence_score": 1.0}'