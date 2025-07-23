"""
Direct AI Service Client
======================

This class handles direct interaction with OpenAI's APIs for speech-to-text,
text completion, and text-to-speech, removing the dependency on the PC server.
"""

import openai
from openai import OpenAI
import asyncio
import io
import tempfile
import numpy as np
import soundfile as sf
import logging
from typing import Optional, Dict, Any
from dataclasses import dataclass
from pathlib import Path

try:
    from ..src.common.colored_logging import get_colored_logger
except ImportError:
    def get_colored_logger(name, level=None):
        return logging.getLogger(name)

logger = get_colored_logger(__name__)

@dataclass
class AIServiceConfig:
    """Configuration for AI services."""
    openai_api_key: str
    whisper_model: str = "whisper-1"
    gpt_model: str = "gpt-4o-mini"
    tts_model: str = "tts-1"
    tts_voice: str = "nova"
    temperature: float = 0.7
    system_prompt: str = "You are a helpful assistant."

class AIServiceClient:
    """
    Handles direct API calls to OpenAI services without relying on a server.
    """
    
    def __init__(self, config: AIServiceConfig):
        """Initialize the AI service client with configuration."""
        self.config = config
        
        # Initialize OpenAI client
        self.client = OpenAI(
            api_key=config.openai_api_key,
            max_retries=3,
            timeout=30.0
        )
        
        # Initialize conversation history
        self.conversation_history = []
        self.max_history = 10  # Keep last 10 exchanges
        
        # Audio processing settings
        self.input_sample_rate = 24000
        self.output_sample_rate = 24000
        
        logger.info("✅ AI Service Client initialized")

    async def process_audio_to_text(self, audio_data: bytes, sample_rate: int = 24000) -> str:
        """
        Convert audio data to text using Whisper ASR.
        
        Args:
            audio_data: Raw PCM audio data (16-bit)
            sample_rate: Sample rate of the audio
            
        Returns:
            Transcribed text
        """
        try:
            # Convert audio to WAV format for Whisper
            with tempfile.NamedTemporaryFile(suffix='.wav', delete=True) as temp_wav:
                # Convert bytes to numpy array
                audio_array = np.frombuffer(audio_data, dtype=np.int16)
                
                # Save as WAV
                sf.write(temp_wav.name, audio_array, sample_rate, format='WAV')
                
                # Send to Whisper
                with open(temp_wav.name, 'rb') as audio_file:
                    logger.debug("Sending audio to Whisper API...")
                    
                    response = self.client.audio.transcriptions.create(
                        model=self.config.whisper_model,
                        file=audio_file,
                        response_format="text"
                    )
                    
                    transcribed_text = response
                    logger.info(f"🎤 Transcribed: {transcribed_text}")
                    return transcribed_text
                    
        except Exception as e:
            logger.error(f"❌ Error in speech-to-text: {e}")
            return ""

    async def process_text_with_llm(self, text: str, context: Optional[Dict[str, Any]] = None) -> str:
        """
        Process text with GPT to generate a response.
        
        Args:
            text: Input text to process
            context: Optional context information
            
        Returns:
            Generated response text
        """
        try:
            # Build messages with history
            messages = [{"role": "system", "content": self.config.system_prompt}]
            
            # Add conversation history
            for msg in self.conversation_history[-self.max_history:]: # keep prompt and summary # FIXME
                messages.append(msg)
            
            # Add current message
            messages.append({"role": "user", "content": text})
            
            logger.debug("Sending text to GPT API...")
            response = self.client.chat.completions.create(
                model=self.config.gpt_model,
                messages=messages,
                temperature=self.config.temperature,
                max_tokens=150,  # Limit response length for faster replies
                stream=True  # Enable streaming
            )
            
            # Process streaming response
            full_response = ""
            for chunk in response:
                if chunk.choices[0].delta.content is not None:
                    content = chunk.choices[0].delta.content
                    full_response += content
                    yield content  # Stream each chunk
            
            # Update conversation history
            self.conversation_history.append({"role": "user", "content": text})
            self.conversation_history.append({"role": "assistant", "content": full_response})
            
            # Trim history if too long
            if len(self.conversation_history) > self.max_history * 2:
                self.conversation_history = self.conversation_history[-self.max_history * 2:]
            
            logger.info(f"💭 Generated response: {full_response}")
            
        except Exception as e:
            logger.error(f"❌ Error in text processing: {e}")
            yield "I apologize, but I encountered an error processing your request."

    async def generate_speech(self, text: str) -> bytes:
        """
        Convert text to speech using OpenAI's TTS.
        
        Args:
            text: Text to convert to speech
            
        Returns:
            Audio data as PCM bytes
        """
        try:
            logger.debug("Sending text to TTS API...")
            
            response = self.client.audio.speech.create(
                model=self.config.tts_model,
                voice=self.config.tts_voice,
                input=text,
                speed=1.0
            )
            
            # Write audio directly to a temporary file
            with tempfile.NamedTemporaryFile(suffix='.mp3', delete=False) as temp_mp3:
                temp_mp3_path = temp_mp3.name
                response.write_to_file(temp_mp3_path)
                
            try:
                # Convert MP3 to PCM using soundfile
                audio_array, sr = sf.read(temp_mp3_path)
                
                # Convert to PCM16
                audio_pcm = (audio_array * 32767).astype(np.int16)
                
                # Return as bytes
                logger.info("🔊 Generated audio response")
                return audio_pcm.tobytes()
                
            finally:
                # Clean up temp file
                import os
                if os.path.exists(temp_mp3_path):
                    os.unlink(temp_mp3_path)
                
        except Exception as e:
            logger.error(f"❌ Error in text-to-speech: {e}")
            return b""

    async def process_complete_interaction(self, audio_data: bytes) -> bytes:
        """
        Process a complete interaction: audio → text → LLM → speech
        
        Args:
            audio_data: Input audio as PCM bytes
            
        Returns:
            Response audio as PCM bytes
        """
        try:
            # 1. Convert speech to text
            text = await self.process_audio_to_text(audio_data)
            if not text:
                return b""
                
            # 2. Process with LLM
            response_text = ""
            async for chunk in self.process_text_with_llm(text):
                response_text += chunk
            
            # 3. Convert response to speech
            response_audio = await self.generate_speech(response_text)
            
            return response_audio
            
        except Exception as e:
            logger.error(f"❌ Error in interaction processing: {e}")
            return b""

    def clear_conversation_history(self):
        """Clear the conversation history."""
        self.conversation_history = []
        logger.info("🧹 Conversation history cleared")
