#!/usr/bin/env python3
"""
AI Service Client with Sample Rate Conversion
===========================================

Fixed version that handles sample rate conversion between:
- USB Audio (48kHz) ↔ OpenAI APIs (24kHz)
"""

import asyncio
import tempfile
import numpy as np
import soundfile as sf
from openai import OpenAI
from typing import Optional, Dict, Any, AsyncGenerator
import logging
from dataclasses import dataclass
from scipy import signal

# Import colored logging
try:
    from src.common.colored_logging import get_colored_logger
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
    Handles direct API calls to OpenAI services with proper sample rate conversion.
    """
    
    def __init__(self, config: AIServiceConfig, usb_sample_rate: int = 48000):
        """Initialize the AI service client with configuration."""
        self.config = config
        self.usb_sample_rate = usb_sample_rate  # USB audio hardware rate
        self.openai_sample_rate = 24000  # OpenAI APIs use 24kHz
        
        # Initialize OpenAI client
        self.client = OpenAI(
            api_key=config.openai_api_key,
            timeout=30.0,
            max_retries=3
        )
        
        # Initialize conversation history
        self.conversation_history = []
        self.max_history = 10  # Keep last 10 exchanges
        
        logger.info(f"✅ AI Service Client initialized")
        logger.info(f"   USB Audio Rate: {self.usb_sample_rate}Hz")
        logger.info(f"   OpenAI API Rate: {self.openai_sample_rate}Hz")

    def resample_audio(self, audio_data: np.ndarray, from_rate: int, to_rate: int) -> np.ndarray:
        """
        Resample audio data from one sample rate to another.
        
        Args:
            audio_data: Audio data as numpy array
            from_rate: Source sample rate
            to_rate: Target sample rate
            
        Returns:
            Resampled audio data
        """
        if from_rate == to_rate:
            return audio_data
            
        # Calculate resampling ratio
        resample_ratio = to_rate / from_rate
        
        # Use scipy's resample for high-quality resampling
        resampled_length = int(len(audio_data) * resample_ratio)
        resampled_audio = signal.resample(audio_data, resampled_length)
        
        logger.debug(f"Resampled audio: {from_rate}Hz → {to_rate}Hz ({len(audio_data)} → {len(resampled_audio)} samples)")
        
        return resampled_audio

    async def process_audio_to_text(self, audio_data: bytes) -> str:
        """
        Convert USB audio data to text using Whisper ASR.
        
        Args:
            audio_data: Raw PCM audio data from USB mic (48kHz, 16-bit)
            
        Returns:
            Transcribed text
        """
        try:
            # Convert bytes to numpy array (48kHz from USB)
            audio_array = np.frombuffer(audio_data, dtype=np.int16).astype(np.float32) / 32768.0
            
            # Resample from USB rate (48kHz) to OpenAI rate (24kHz)
            resampled_audio = self.resample_audio(audio_array, self.usb_sample_rate, self.openai_sample_rate)
            
            # Convert back to int16
            resampled_int16 = (resampled_audio * 32767).astype(np.int16)
            
            # Save as WAV for Whisper
            with tempfile.NamedTemporaryFile(suffix='.wav', delete=True) as temp_wav:
                sf.write(temp_wav.name, resampled_int16, self.openai_sample_rate, format='WAV')
                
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

    async def process_text_with_llm(self, text: str, context: Optional[Dict[str, Any]] = None) -> AsyncGenerator[str, None]:
        """
        Process text with GPT to generate a response.
        
        Args:
            text: Input text to process
            context: Optional context dictionary
            
        Yields:
            Response text chunks
        """
        try:
            # Add to conversation history
            self.conversation_history.append({"role": "user", "content": text})
            
            # Trim history if too long
            if len(self.conversation_history) > self.max_history * 2:
                self.conversation_history = self.conversation_history[-self.max_history * 2:]
            
            # Prepare messages
            messages = [
                {"role": "system", "content": self.config.system_prompt}
            ] + self.conversation_history
            
            logger.debug("Sending text to GPT API...")
            
            # Stream response
            stream = self.client.chat.completions.create(
                model=self.config.gpt_model,
                messages=messages,
                temperature=self.config.temperature,
                stream=True
            )
            
            full_response = ""
            for chunk in stream:
                if chunk.choices[0].delta.content is not None:
                    content = chunk.choices[0].delta.content
                    full_response += content
                    yield content
            
            # Add assistant response to history
            self.conversation_history.append({"role": "assistant", "content": full_response})
            logger.info(f"🤖 GPT Response: {full_response}")
            
        except Exception as e:
            logger.error(f"❌ Error in LLM processing: {e}")
            yield ""

    async def generate_speech(self, text: str) -> bytes:
        """
        Convert text to speech and return as USB-compatible audio.
        
        Args:
            text: Text to convert to speech
            
        Returns:
            Audio data as PCM bytes (48kHz, 16-bit) for USB speaker
        """
        try:
            logger.debug("Sending text to TTS API...")
            
            response = self.client.audio.speech.create(
                model=self.config.tts_model,
                voice=self.config.tts_voice,
                input=text,
                speed=1.0
            )
            
            # Write audio to temporary file
            with tempfile.NamedTemporaryFile(suffix='.mp3', delete=False) as temp_mp3:
                temp_mp3_path = temp_mp3.name
                response.write_to_file(temp_mp3_path)
                
            try:
                # Read TTS audio (24kHz from OpenAI)
                audio_array, sr = sf.read(temp_mp3_path)
                
                # Ensure we got the expected sample rate
                if sr != self.openai_sample_rate:
                    logger.warning(f"Unexpected TTS sample rate: {sr}Hz (expected {self.openai_sample_rate}Hz)")
                
                # If stereo, convert to mono
                if len(audio_array.shape) > 1:
                    audio_array = np.mean(audio_array, axis=1)
                
                # Resample from OpenAI rate (24kHz) to USB rate (48kHz)
                resampled_audio = self.resample_audio(audio_array, sr, self.usb_sample_rate)
                
                # Convert to stereo for USB speaker (duplicate mono to both channels)
                stereo_audio = np.column_stack((resampled_audio, resampled_audio))
                
                # Convert to int16
                audio_pcm = (stereo_audio * 32767).astype(np.int16)
                
                logger.info(f"🔊 Generated audio: {sr}Hz → {self.usb_sample_rate}Hz, stereo")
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
            audio_data: Input audio as PCM bytes (48kHz from USB mic)
            
        Returns:
            Response audio as PCM bytes (48kHz for USB speaker)
        """
        try:
            # 1. Convert speech to text (48kHz → 24kHz → text)
            text = await self.process_audio_to_text(audio_data)
            if not text:
                return b""
                
            # 2. Process with LLM
            response_text = ""
            async for chunk in self.process_text_with_llm(text):
                response_text += chunk
            
            # 3. Convert response to speech (text → 24kHz → 48kHz)
            response_audio = await self.generate_speech(response_text)
            
            return response_audio
            
        except Exception as e:
            logger.error(f"❌ Error in interaction processing: {e}")
            return b""

    def clear_conversation_history(self):
        """Clear the conversation history."""
        self.conversation_history = []
        logger.info("🧹 Conversation history cleared")
