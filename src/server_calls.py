from openai import OpenAI
import os
import io  # Add this import for BytesIO
import tempfile  # Add this import for temporary files
from collections import deque
import json
from utils import dict_list_to_space_separated_str, convert_json_to_dict
from src.server.audio_utils import pcm_to_wav_bytes

# Setup colored logging
try:
    from src.common.colored_logging import get_colored_logger
except ImportError:
    import logging
    def get_colored_logger(name, level=None):
        return logging.getLogger(name)

logger = get_colored_logger(__name__)

# Initialize OpenAI client only if API key is available
try:
    client = OpenAI()
except Exception as e:
    print(f"OpenAI client not initialized: {e}")
    client = None

# def call_moderation_client(model_name, prompt: str) -> str:
#     print(prompt)
#     response = client.moderations.create(
#         model=model_name,
#         input=prompt,
#     )   
#     print(response)
#     return response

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
    # need to modify this to use the OpenAI client for faster response times #TODO
    def __init__(self, model_name="gpt-4o-mini", system_message='', temperature=0.2, memory=True, user=None):
        self.model_name = model_name
        self.temperature = temperature
        self.memory = memory
        self.user = user
        if system_message == '':
            print("No system message provided, quitting")
            quit()
        self.system_message = {"role": "system", "content": system_message}

        if self.memory:
            self.mem_messages = deque()
            self.mem_messages.append(self.system_message)
        else:
            self.mem_messages = None

    def call(self, user_message: str) -> str:
        """
        Calls the LLM with the provided user message and returns the response.
        
        :param user_message: The message from the user.
        :param user: The user object containing user information.
        :return: The response from the LLM.
        can be used for initial call as well as subsequent calls with memory.
        """
        if self.mem_messages is not None:
            self.mem_messages.append({"role": "user", "content": user_message})
            response = call_model_with_prompt(self.model_name, dict_list_to_space_separated_str(list(self.mem_messages)), \
                                              self.user.device_name)
            self.mem_messages.append({"role": "assistant", "content": response})
        else:
            prompt = self.system_message + [{"role": "user", "content": user_message}]
            response = call_model_with_prompt(self.model_name, dict_list_to_space_separated_str(prompt), self.user.device_name)
        
        return response


def call_whisper_client(audio_file_path, model_name="gpt-4o-mini-transcribe", language=None):
    """
    Calls the Whisper client to transcribe the audio data.
    
    :param audio_file_path: Path to the temporary file containing audio data in WAV format.
    :param model_name: The name of the Whisper model to use.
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
            # Prepare transcription call parameters
            transcription_kwargs = {
                "model": model_name,
                "file": audio_file_handle,
                "response_format": "text"
            }
            
            # Add language parameter if specified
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


def call_model_with_prompt_simple(prompt: str, model_name: str = "gpt-4o-mini", user: str = "default") -> str:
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