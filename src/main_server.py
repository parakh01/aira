#!/usr/bin/env python3
"""
Complete example showing how to use the audio buffer management with real ASR integration.
This demonstrates the full pipeline: WebSocket → Audio Buffer → ASR → LLM → TTS → Response
"""

import asyncio
import logging
import base64
import tempfile
import os
import sys
from pathlib import Path
import openai
import shutil
import numpy as np

# Add the parent directory to the path so we can import from src
sys.path.append(str(Path(__file__).parent.parent))

from src.server.websocket_server import RealtimeWebSocketServer
from src.server.audio_utils import (
    pcm_to_wav_bytes,
    save_audio_to_file,
    get_audio_info,
    validate_pcm_audio,
    split_audio_chunks
)
from src.server.server_calls import call_whisper_client
from websockets.server import WebSocketServerProtocol
from typing import Dict, Any, Optional
from src.options.streaming_config import streaming_config
from src.common.colored_logging import setup_colored_logging, get_colored_logger
from src.server.user_mapping import user_mapping_manager
from src.server.user_profile import UserProfile
from src.server.validate_prompt import InputValidator
# from tts_utils import create_basic_tts

# Setup colored logging
setup_colored_logging(level=logging.INFO)
logger = get_colored_logger(__name__)

class ProductionRealtimeServer(RealtimeWebSocketServer):
    """
    Production-ready realtime server with complete ASR/LLM/TTS integration.
    Shows how to use get_committed_audio_buffer() in a real application.
    """
    
    def __init__(self, host: str = "localhost", port: int = 8765, save_debug_audio: bool = True):
        super().__init__(host, port)
        self.save_debug_audio = save_debug_audio
        
        # Streaming processing support
        self.streaming_processors = {}  # websocket -> streaming processor
        self.enable_partial_responses = False  # Disable partial responses by default to avoid interrupting user
        
        # User mapping and validation
        self.user_mapping_manager = user_mapping_manager
        self.input_validators = {}  # websocket -> InputValidator instance
        
        # # Initialize TTS engine with auto-selection for best quality
        # self.tts_engine = create_basic_tts(
        #     engine="auto",     # Auto-select best engine (macOS TTS on macOS)
        #     rate=180,          # Slightly faster speech rate
        #     volume=0.9         # Volume level
        # )
        
        # if not self.tts_engine:
        #     logger.warning("⚠️  TTS engine not available, will use mock audio")
        # else:
        #     logger.info("✅ TTS engine initialized successfully")
        
        # Initialize your ASR/LLM clients here
        # self.asr_client = YourASRClient()
        # self.llm_client = YourLLMClient()
    
    def get_user_profile_for_client(self, websocket: WebSocketServerProtocol) -> Optional[UserProfile]:
        """
        Get the user profile for a specific client based on their device_name.
        
        Args:
            websocket: The client websocket connection
            
        Returns:
            UserProfile if found, None otherwise
        """
        client_prefs = self.get_client_preferences(websocket)
        device_name = client_prefs.get('device_name')
        
        if device_name:
            user_profile = self.user_mapping_manager.get_user_by_device_name(device_name)
            if user_profile:
                logger.info(f"👤 Found user profile for device '{device_name}': {user_profile.child_names[0]} (age {user_profile.child_ages[0]})")
                return user_profile
            else:
                logger.warning(f"⚠️  No user profile found for device '{device_name}', using default")
        else:
            logger.warning("⚠️  No device_name provided by client, using default user profile")
        
        # Return default user profile for safety
        return self.user_mapping_manager.get_default_user()
    
    def get_input_validator_for_client(self, websocket: WebSocketServerProtocol) -> InputValidator:
        """
        Get or create an InputValidator for a specific client.
        
        Args:
            websocket: The client websocket connection
            
        Returns:
            InputValidator instance for the client
        """
        if websocket not in self.input_validators:
            user_profile = self.get_user_profile_for_client(websocket)
            if user_profile:
                self.input_validators[websocket] = InputValidator(user_profile)
                logger.info(f"🛡️  Created InputValidator for user: {user_profile.child_names[0]}")
            else:
                # Fallback to default user
                default_user = self.user_mapping_manager.get_default_user()
                self.input_validators[websocket] = InputValidator(default_user)
                logger.warning("🛡️  Created InputValidator with default user profile")
        
        return self.input_validators[websocket]
    
    async def process_audio_and_respond(self, websocket: WebSocketServerProtocol, item_id: str):
        """
        Complete audio processing pipeline using get_committed_audio_buffer().
        """
        logger.info(f"🎤 Processing audio for item: {item_id}")
        
        try:
            # Step 1: Get the committed audio buffer
            audio_bytes = self.get_committed_audio_buffer(websocket)
            
            if not audio_bytes:
                logger.warning("❌ No audio data in buffer")
                await self.send_error_response(websocket, "No audio data received")
                return
            
            # Step 2: Validate and analyze the audio
            if not validate_pcm_audio(audio_bytes):
                logger.warning("❌ Invalid audio format")
                await self.send_error_response(websocket, "Invalid audio format")
                return
            
            # Get audio information
            audio_info = get_audio_info(audio_bytes)
            logger.info(f"📊 Audio info: {audio_info}")
            
            # Step 3: Save debug audio if enabled
            if self.save_debug_audio:
                os.makedirs('audio_files', exist_ok=True)
                debug_filename = f"audio_files/received_audio_{item_id}.wav"
                save_audio_to_file(audio_bytes, debug_filename)
                logger.info(f"💾 Saved debug audio: {debug_filename}")
            
            # Step 4: Process with ASR
            logger.info("🔤 Starting ASR processing...")
            transcribed_text = await self.process_with_asr(audio_bytes)
            
            if not transcribed_text.strip():
                logger.warning("❌ ASR returned empty text")
                await self.send_error_response(websocket, "Could not transcribe audio")
                return
            
            logger.info(f"✅ ASR result: '{transcribed_text}'")
            
            # Step 5: Process with LLM
            logger.info("🧠 Starting LLM processing...")
            client_prefs = self.get_client_preferences(websocket)
            response_text = await self.process_with_llm(transcribed_text, client_preferences=client_prefs, websocket=websocket)
            logger.info(f"✅ LLM response: '{response_text}'")
            
            # Step 6: Generate audio response with TTS
            logger.info("🔊 Starting TTS processing...")
            
            # Use streaming TTS if enabled in config for lower latency
            if streaming_config.tts_streaming:
                response_id = f"resp_{self.generate_event_id()}"
                output_item_id = f"item_{self.generate_event_id()}"
                
                # Create response
                await self.send_event(websocket, {
                    "event_id": self.generate_event_id(),
                    "type": "response.created",
                    "response": {
                        "id": response_id,
                        "object": "realtime.response",
                        "status": "in_progress",
                        "output": []
                    }
                })
                
                # Add output item
                await self.send_event(websocket, {
                    "event_id": self.generate_event_id(),
                    "type": "response.output_item.added",
                    "response_id": response_id,
                    "output_index": 0,
                    "item": {
                        "id": output_item_id,
                        "object": "realtime.item",
                        "type": "message",
                        "role": "assistant",
                        "content": []
                    }
                })
                
                # Use streaming TTS
                await self.process_with_streaming_tts(
                    response_text, 
                    websocket, 
                    response_id, 
                    output_item_id, 
                    client_prefs
                )
                
                # Finish response
                await self.send_event(websocket, {
                    "event_id": self.generate_event_id(),
                    "type": "response.done",
                    "response": {
                        "id": response_id,
                        "object": "realtime.response",
                        "status": "completed",
                        "output": []
                    }
                })
            else:
                # Use traditional TTS with complete audio generation
                response_audio_bytes = await self.process_with_tts(response_text, client_preferences=client_prefs)
                
                # Step 7: Send the complete response
                await self.send_complete_response(
                    websocket, 
                    item_id, 
                    transcribed_text, 
                    response_text, 
                    response_audio_bytes
                )
            
            logger.info(f"✅ Complete processing finished for item: {item_id}")
            
        except Exception as e:
            logger.error(f"❌ Error in audio processing: {e}")
            await self.send_error_response(websocket, f"Processing error: {str(e)}")
        
        finally:
            # Always clear the buffer after processing
            self.clear_audio_buffer(websocket)
            logger.debug("🧹 Audio buffer cleared")
    
    async def process_with_asr(self, audio_bytes: bytes, client_preferences: Dict[str, Any] = None) -> str:
        """
        Process audio with ASR (Speech-to-Text).
        Replace this with your actual ASR implementation.
        """
        client_preferences = client_preferences or {}
        logger.info(f"🎤 Processing {len(audio_bytes)} bytes with ASR")
        
        # Option 1: OpenAI Whisper (openai api)
        return await self.whisper_transcribe(audio_bytes, client_preferences)
        
        # Option 2: Azure Speech Services
        # return await self.azure_speech_transcribe(audio_bytes)
        
        # Option 3: Google Speech-to-Text
        # return await self.google_speech_transcribe(audio_bytes)
        
        # Mock implementation for demonstration
        await asyncio.sleep(0.1)  # Simulate processing time
        mock_text = "Hello, I heard your audio message. This is a mock transcription."
        logger.info(f"🔤 Mock ASR result: {mock_text}")
        return mock_text
    
    async def whisper_transcribe(self, audio_bytes: bytes, client_preferences: Dict[str, Any] = None) -> str:
        """Example: OpenAI Whisper transcription with async optimization for faster processing."""
        client_preferences = client_preferences or {}

        # Use client preferences for ASR processing with optimized defaults
        input_format = client_preferences.get('input_audio_format', 'pcm16')
        model_name = client_preferences.get('asr_model', None) or 'whisper-1'  # Use faster model
        language = client_preferences.get('language', None) or 'en'
        
        logger.debug(f"ASR preferences - Model: {model_name}, Format: {input_format}, Language: {language}")
        
        try:
            # Convert PCM to WAV for Whisper
            wav_bytes = pcm_to_wav_bytes(audio_bytes, sample_rate=24000)
            
            # Create temporary file for Whisper
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as temp_file:
                temp_filename = temp_file.name
                temp_file.write(wav_bytes)
            
            # Call async Whisper for better performance
            from src.server.server_calls import call_whisper_client_async
            transcription = await call_whisper_client_async(
                temp_filename, 
                model_name=model_name,
                language=language
            )

            # TODO use transcription for detecting if it matches a pattern such as turn on music
            
            # Clean up temp file
            os.unlink(temp_filename)
            
            return transcription
            
        except Exception as e:
            logger.error(f"Whisper transcription error: {e}")
            return "Transcription failed"
    
    async def process_with_llm(self, text: str, client_preferences: Dict[str, Any] = None, websocket: WebSocketServerProtocol = None) -> str:
        """
        Process transcribed text with LLM using async optimizations for faster response.
        Now includes input validation based on user profile.
        """
        client_preferences = client_preferences or {}
        logger.info(f"🧠 Processing with LLM: '{text}'")

        # Step 1: Input Validation (run concurrently if possible)
        validation_task = None
        if websocket:
            try:
                input_validator = self.get_input_validator_for_client(websocket)
                # Run validation in background while preparing LLM call
                validation_task = asyncio.create_task(
                    asyncio.to_thread(input_validator.validate_user_text, text)
                )
            except Exception as e:
                logger.error(f"🛡️  Input validation setup error: {e}")

        # Use client preferences for LLM processing with optimized defaults
        model = client_preferences.get('model', 'gpt-4o-mini')  # Use faster model
        temperature = client_preferences.get('temperature', 0.2)
        instructions = client_preferences.get('instructions', 'You are a helpful assistant.')
        max_tokens = client_preferences.get('max_response_output_tokens', 150)  # Limit tokens for faster response
        memory_enabled = client_preferences.get('memory', True)
        max_memory_length = client_preferences.get('max_memory_length', 15)  # Reduce memory for faster processing
        
        logger.debug(f"LLM preferences - Model: {model}, Temperature: {temperature}, Max tokens: {max_tokens}, Memory: {memory_enabled}")

        try:
            # Get user profile for LLM call
            user_profile = None
            if websocket:
                user_profile = self.get_user_profile_for_client(websocket)
            
            # Create or get existing LLM instance for this websocket connection
            llm_key = id(websocket) if websocket else "default"
            if not hasattr(self, 'llm_instances'):
                self.llm_instances = {}
            
            # Create new LLM instance if it doesn't exist or if memory is disabled
            if llm_key not in self.llm_instances or not memory_enabled:
                from src.server.server_calls import LLMCall
                
                self.llm_instances[llm_key] = LLMCall(
                    model_name=model,
                    system_message=instructions,
                    temperature=temperature,
                    memory=memory_enabled,
                    user=user_profile,
                    max_memory_length=max_memory_length
                )
                logger.info(f"🧠 Created new LLM instance with memory={memory_enabled}, max_memory_length={max_memory_length}")
            
            # Wait for validation if it was started
            if validation_task:
                try: # TODO see the timeout issue, why is this so slow?
                    is_valid = await asyncio.wait_for(validation_task, timeout=4.0)  # Don't wait too long
                    if not is_valid:
                        logger.warning(f"🛡️  Input validation failed for: '{text}'")
                        return "I'm sorry, but I can't help with that request. Let's talk about something fun and safe instead!"
                    else:
                        logger.info(f"🛡️  Input validation passed for: '{text}'")
                except asyncio.TimeoutError:
                    logger.warning("🛡️  Input validation timed out, proceeding anyway")
                except Exception as e:
                    logger.error(f"🛡️  Input validation error: {e}")
            
            # Call the LLM async for better performance
            llm_instance = self.llm_instances[llm_key]
            response = await llm_instance.call_async(text, max_tokens=max_tokens)
            
            logger.info(f"🧠 LLM response: {response}")
            return response
            
        except Exception as e:
            logger.error(f"🧠 Error in LLM processing: {e}")
            # Fallback response
            return f"I understand you said: '{text}'. I'm having trouble processing that right now, but I'm here to help!"
    
    async def process_with_tts(self, text: str, client_preferences: Dict[str, Any] = None) -> bytes:
        """
        Convert text to speech with TTS using streaming synthesis.
        Generates audio in real-time optimized for the 24kHz sample rate.
        """
        client_preferences = client_preferences or {}
        logger.info(f"🔊 Converting to speech: '{text}'")
        
        # Use client preferences for TTS processing
        voice = client_preferences.get('voice', 'alloy')
        output_format = client_preferences.get('output_audio_format', 'pcm16')
        speed = client_preferences.get('speed', 1.0)
        
        # Validate and sanitize voice parameter - ensure we have a valid OpenAI voice
        valid_openai_voices = {'nova', 'shimmer', 'echo', 'onyx', 'fable', 'alloy', 'ash', 'sage', 'coral'}
        if voice not in valid_openai_voices:
            logger.warning(f"Invalid voice '{voice}' requested, using 'alloy' as fallback")
            voice = 'alloy'
        
        # Ensure speed is not None
        if speed is None:
            speed = 1.0
        
        logger.debug(f"TTS preferences - Voice: {voice}, Format: {output_format}, Speed: {speed}")
        
        try:
            # Use streaming TTS synthesis
            audio_bytes = await self._synthesize_streaming_tts(text, voice, speed, output_format)
            if audio_bytes and len(audio_bytes) > 0:
                logger.info(f"🔊 Generated {len(audio_bytes)} bytes of streaming audio using voice '{voice}'")
                return audio_bytes
            else:
                logger.warning("Streaming TTS returned empty audio, falling back to mock")
        except Exception as e:
            logger.error(f"Streaming TTS error: {e}, falling back to mock")
        
        # Fallback to mock implementation
        await asyncio.sleep(0.1)  # Simulate processing time
        
        # Generate mock audio (silence) proportional to text length
        words = len(text.split())
        duration_seconds = max(1, words * 0.3)  # ~0.3 seconds per word
        samples = int(24000 * duration_seconds)  # 24kHz sample rate
        mock_audio = b'\x00' * (samples * 2)  # 16-bit silence
        
        logger.info(f"🔊 Generated {len(mock_audio)} bytes of mock audio ({duration_seconds}s) using voice '{voice}'")
        return mock_audio
    
    async def _synthesize_streaming_tts(self, text: str, voice: str = 'alloy', speed: float = 1.0, output_format: str = 'pcm16') -> bytes:
        """
        Synthesize text to speech using streaming TTS optimized for real-time use.
        Generates audio at 24kHz sample rate with minimal latency.
        """
        try:
            # Use configuration to determine TTS engine preference
            engine_preference = streaming_config.tts_engine_preference
            quality_level = streaming_config.tts_quality_level
            
            logger.debug(f"TTS synthesis with engine='{engine_preference}', quality='{quality_level}'")
            
            # Try engines in order of preference
            if engine_preference == "auto":
                # Auto-select best available engine
                if hasattr(openai, 'api_key') and openai.api_key:
                    return await self._openai_streaming_tts(text, voice, speed, quality_level)
                elif sys.platform == 'darwin':
                    return await self._macos_streaming_tts(text, voice, speed, quality_level)
                else:
                    return await self._generate_synthetic_speech(text, speed, quality_level)
            elif engine_preference == "openai":
                return await self._openai_streaming_tts(text, voice, speed, quality_level)
            elif engine_preference == "macos" and sys.platform == 'darwin':
                return await self._macos_streaming_tts(text, voice, speed, quality_level)
            elif engine_preference == "synthetic":
                return await self._generate_synthetic_speech(text, speed, quality_level)
            else:
                # Fallback to synthetic
                logger.warning(f"Requested TTS engine '{engine_preference}' not available, using synthetic")
                return await self._generate_synthetic_speech(text, speed, quality_level)
            
        except Exception as e:
            logger.error(f"Error in streaming TTS synthesis: {e}")
            # Final fallback
            return await self._generate_synthetic_speech(text, speed, "draft")

    async def _macos_streaming_tts(self, text: str, voice: str = 'alloy', speed: float = 1.0, quality_level: str = "standard") -> bytes:
        """
        Use macOS built-in TTS with streaming optimization.
        Converts system TTS output to 24kHz PCM format.
        """
        import subprocess
        import tempfile
        
        try:
            # Map voice names to macOS voices
            macos_voices = {
                'alloy': 'Samantha',
                'echo': 'Alex', 
                'fable': 'Victoria',
                'onyx': 'Daniel',
                'nova': 'Karen',
                'shimmer': 'Tessa',
                'ash': 'Daniel',      # Additional OpenAI voices
                'sage': 'Alex',
                'coral': 'Victoria'
            }
            
            macos_voice = macos_voices.get(voice, 'Samantha')
            
            # Create temporary file for audio output
            with tempfile.NamedTemporaryFile(suffix='.aiff', delete=False) as temp_file:
                temp_filename = temp_file.name
            
            # Calculate speaking rate (words per minute)
            # Normal rate is ~150 WPM, adjust based on speed parameter
            if speed is None:
                speed = 1.0 # TODO FIXME
            rate = int(150 * speed)
            
            # Use macOS 'say' command to generate AIFF file (default format)
            # We'll convert to PCM afterward for consistent 24kHz output
            cmd = [
                'say',
                '-v', macos_voice,
                '-r', str(rate),
                '-o', temp_filename,
                text
            ]
            
            logger.debug(f"Running macOS TTS: {' '.join(cmd)}")
            
            # Run TTS command asynchronously
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            stdout, stderr = await process.communicate()
            
            if process.returncode != 0:
                logger.error(f"macOS TTS failed: {stderr.decode()}")
                raise Exception(f"TTS command failed with code {process.returncode}")
            
            # Convert AIFF to PCM and resample to 24kHz
            audio_bytes = await self._convert_audio_to_24khz_pcm(temp_filename)

            if self.save_debug_audio:
                os.makedirs('/Users/parakh/aira/src/audio_files', exist_ok=True)
                debug_filename = f"/Users/parakh/aira/src/audio_files/tts_macos_{voice}_{self.generate_event_id()}.wav"
                save_audio_to_file(audio_bytes, debug_filename)
                logger.info(f"💾 Saved TTS debug audio: {debug_filename}")
        
            
            # Clean up temp file
            os.unlink(temp_filename)
            
            logger.info(f"✅ macOS TTS generated {len(audio_bytes)} bytes at 24kHz (quality: {quality_level})")
            return audio_bytes
            
        except Exception as e:
            logger.error(f"macOS TTS error: {e}")
            raise

    async def _openai_streaming_tts(self, text: str, voice: str = 'alloy', speed: float = 1.0, quality_level: str = "standard") -> bytes:
        """
        Use OpenAI TTS API with streaming optimization.
        """
        try:
            # Create OpenAI client
            client = openai.AsyncOpenAI()
            
            # Validate voice parameter - OpenAI only accepts specific voices
            valid_openai_voices = {'nova', 'shimmer', 'echo', 'onyx', 'fable', 'alloy', 'ash', 'sage', 'coral'}
            if voice not in valid_openai_voices:
                logger.warning(f"Invalid voice '{voice}' for OpenAI TTS, using 'alloy' as fallback")
                voice = 'alloy'
            
            # Choose model based on quality level
            if quality_level == "draft":
                model = "tts-1"  # Faster model
            elif quality_level == "high":
                model = "tts-1-hd"  # Higher quality model
            else:  # standard
                model = "tts-1"  # Balanced model
            
            # Generate speech using OpenAI TTS
            response = await client.audio.speech.create(
                model=model,
                voice=voice,
                input=text,
                response_format="pcm",  # Raw PCM format
                speed=speed
            )
            
            # OpenAI returns 24kHz PCM by default
            audio_bytes = response.content
            
            logger.info(f"✅ OpenAI TTS generated {len(audio_bytes)} bytes (model: {model}, quality: {quality_level})")
            return audio_bytes
            
        except Exception as e:
            logger.error(f"OpenAI TTS error: {e}")
            raise

    async def _convert_audio_to_24khz_pcm(self, input_file: str) -> bytes:
        """
        Convert audio file to 24kHz 16-bit PCM format using FFmpeg or SoX.
        """
        import subprocess
        import tempfile
        
        try:
            # Try FFmpeg first (more common)
            with tempfile.NamedTemporaryFile(suffix='.raw', delete=False) as temp_file:
                output_filename = temp_file.name
            
            # FFmpeg command to convert to 24kHz 16-bit PCM
            cmd = [
                'ffmpeg',
                '-i', input_file,
                '-ar', '24000',        # Sample rate: 24kHz
                '-ac', '1',            # Mono channel
                '-f', 's16le',         # 16-bit little-endian PCM
                '-y',                  # Overwrite output
                output_filename
            ]
            
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            stdout, stderr = await process.communicate()
            
            if process.returncode != 0:
                # Try SoX as fallback
                return await self._convert_with_sox(input_file)
            
            # Read converted audio
            with open(output_filename, 'rb') as f:
                audio_bytes = f.read()
            
            # Clean up temp file
            os.unlink(output_filename)
            
            return audio_bytes
            
        except Exception as e:
            logger.error(f"Audio conversion error: {e}")
            # Fallback to simple file reading if conversion fails
            try:
                with open(input_file, 'rb') as f:
                    return f.read()
            except:
                raise e

    async def _convert_with_sox(self, input_file: str) -> bytes:
        """
        Fallback audio conversion using SoX.
        """
        import subprocess
        import tempfile
        
        with tempfile.NamedTemporaryFile(suffix='.raw', delete=False) as temp_file:
            output_filename = temp_file.name
        
        cmd = [
            'sox',
            input_file,
            '-r', '24000',         # Sample rate: 24kHz  
            '-c', '1',             # Mono
            '-b', '16',            # 16-bit
            '-e', 'signed-integer', # Signed PCM
            '-t', 'raw',           # Raw format
            output_filename
        ]
        
        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        
        stdout, stderr = await process.communicate()
        
        if process.returncode != 0:
            raise Exception(f"SoX conversion failed: {stderr.decode()}")
        
        with open(output_filename, 'rb') as f:
            audio_bytes = f.read()
        
        os.unlink(output_filename)
        return audio_bytes

    async def _generate_synthetic_speech(self, text: str, speed: float = 1.0, quality_level: str = "standard") -> bytes:
        """
        Generate synthetic speech using simple waveform synthesis.
        This is a fallback when no real TTS is available.
        """
        import math
        import numpy as np
        
        try:
            # Ensure speed is not None (fix for NoneType multiplication error)
            if speed is None:
                speed = 1.0
                
            # Estimate duration based on text length and speed
            words = len(text.split())
            chars = len(text)
            
            # Base duration: ~150 words per minute, adjusted by speed
            base_wpm = 150 * speed
            duration_from_words = (words / base_wpm) * 60
            
            # Alternative duration: ~10 characters per second, adjusted by speed  
            duration_from_chars = (chars / (10 * speed))
            
            # Use the longer of the two estimates for more natural pacing
            duration_seconds = max(duration_from_words, duration_from_chars, 0.5)
            
            if quality_level is None:
                quality_level = "standard"

            # Adjust quality parameters based on quality level
            if quality_level == "draft":
                sample_rate = 16000  # Lower sample rate for speed
                num_harmonics = 2    # Fewer harmonics
                noise_level = 0.08   # More noise for speed
            elif quality_level == "high":
                sample_rate = 24000  # Full sample rate
                num_harmonics = 6    # More harmonics for richness
                noise_level = 0.02   # Less noise for quality
            else:  # standard
                sample_rate = 24000  # Standard sample rate
                num_harmonics = 4    # Balanced harmonics
                noise_level = 0.05   # Moderate noise
            
            # Generate synthetic speech using oscillators
            samples = int(sample_rate * duration_seconds)
            
            # Create a base frequency pattern that varies with text
            base_freq = 150  # Base fundamental frequency (Hz)
            
            # Generate time array
            t = np.linspace(0, duration_seconds, samples)
            
            # Create varying fundamental frequency based on text content
            freq_variation = np.sin(2 * np.pi * t * 0.3) * 20  # Slow pitch variation
            fundamental = base_freq + freq_variation
            
            # Generate harmonics for more natural sound
            audio = np.zeros(samples)
            
            # Add multiple harmonics with decreasing amplitude
            for harmonic in range(1, num_harmonics + 1):
                amplitude = 1.0 / harmonic  # Decreasing amplitude
                freq = fundamental * harmonic
                
                # Add some frequency modulation for naturalness
                phase_mod = np.sin(2 * np.pi * t * 2) * 0.1
                harmonic_wave = amplitude * np.sin(2 * np.pi * freq * t + phase_mod)
                
                audio += harmonic_wave
            
            # Apply envelope to avoid clicks
            envelope_duration = min(0.1, duration_seconds / 4)  # 100ms or 1/4 of total duration
            envelope_samples = int(sample_rate * envelope_duration)
            
            # Create fade-in
            if envelope_samples > 0:
                fade_in = np.linspace(0, 1, envelope_samples)
                audio[:envelope_samples] *= fade_in
                
                # Create fade-out
                fade_out = np.linspace(1, 0, envelope_samples)
                audio[-envelope_samples:] *= fade_out
            
            # Add some noise for naturalness
            noise = np.random.normal(0, noise_level, samples)
            audio += noise
            
            # Normalize and convert to 16-bit PCM
            audio = np.clip(audio, -1.0, 1.0)
            audio_int16 = (audio * 32767).astype(np.int16)
            
            # Resample to 24kHz if needed
            if sample_rate != 24000:
                from scipy import signal
                resampled_audio = signal.resample(audio_int16, int(len(audio_int16) * 24000 / sample_rate))
                audio_int16 = resampled_audio.astype(np.int16)
            
            # Convert to bytes
            audio_bytes = audio_int16.tobytes()
            
            logger.info(f"✅ Generated {len(audio_bytes)} bytes of synthetic speech ({duration_seconds:.1f}s, quality: {quality_level})")
            return audio_bytes
            
        except Exception as e:
            logger.error(f"Synthetic speech generation error: {e}")
            # Final fallback: return silence
            samples = int(24000 * max(1, len(text) * 0.1))  # 0.1s per character
            silence = b'\x00' * (samples * 2)  # 16-bit silence
            return silence
    
    async def send_complete_response(self, websocket: WebSocketServerProtocol, item_id: str, 
                                   input_text: str, response_text: str, audio_bytes: bytes):
        """Send a complete response with text and audio."""
        response_id = f"resp_{self.generate_event_id()}"
        output_item_id = f"item_{self.generate_event_id()}"
        
        logger.info(f"📤 Sending complete response: {len(audio_bytes)} bytes audio")
        
        # 1. Create response
        await self.send_event(websocket, {
            "event_id": self.generate_event_id(),
            "type": "response.created",
            "response": {
                "id": response_id,
                "object": "realtime.response",
                "status": "in_progress",
                "output": []
            }
        })
        
        # 2. Add output item
        await self.send_event(websocket, {
            "event_id": self.generate_event_id(),
            "type": "response.output_item.added",
            "response_id": response_id,
            "output_index": 0,
            "item": {
                "id": output_item_id,
                "object": "realtime.item",
                "type": "message",
                "role": "assistant",
                "content": []
            }
        })
        
        # 3. Send audio content
        await self.send_streaming_audio_response(websocket, response_id, output_item_id, audio_bytes, response_text)
    
    async def send_streaming_audio_response(self, websocket: WebSocketServerProtocol, 
                                          response_id: str, item_id: str, 
                                          audio_bytes: bytes, transcript: str = ""):
        """Send audio response in streaming chunks."""
        
        # Add audio content part
        await self.send_event(websocket, {
            "event_id": self.generate_event_id(),
            "type": "response.content_part.added",
            "response_id": response_id,
            "item_id": item_id,
            "output_index": 0,
            "content_index": 0,
            "part": {
                "type": "audio",
                "audio": ""
            }
        })
        
        # Stream audio in chunks
        audio_chunks = split_audio_chunks(audio_bytes, chunk_size_bytes=streaming_config.audio_chunk_size)
        logger.info(f"🎵 Streaming audio in {len(audio_chunks)} chunks")
        
        for i, chunk in enumerate(audio_chunks):
            encoded_chunk = base64.b64encode(chunk).decode()
            
            await self.send_event(websocket, {
                "event_id": self.generate_event_id(),
                "type": "response.audio.delta",
                "response_id": response_id,
                "item_id": item_id,
                "output_index": 0,
                "content_index": 0,
                "delta": encoded_chunk
            })
        
        # Send transcript
        if transcript:
            await self.send_event(websocket, {
                "event_id": self.generate_event_id(),
                "type": "response.audio.transcript.delta",
                "response_id": response_id,
                "item_id": item_id,
                "output_index": 0,
                "content_index": 0,
                "delta": transcript
            })
            
            await self.send_event(websocket, {
                "event_id": self.generate_event_id(),
                "type": "response.audio.transcript.done",
                "response_id": response_id,
                "item_id": item_id,
                "output_index": 0,
                "content_index": 0,
                "transcript": transcript
            })
        
        # Finish audio
        await self.send_event(websocket, {
            "event_id": self.generate_event_id(),
            "type": "response.audio.done",
            "response_id": response_id,
            "item_id": item_id,
            "output_index": 0,
            "content_index": 0
        })
        
        # Finish response
        await self.send_event(websocket, {
            "event_id": self.generate_event_id(),
            "type": "response.done",
            "response": {
                "id": response_id,
                "object": "realtime.response",
                "status": "completed",
                "output": []
            }
        })
        
        logger.info("✅ Streaming response completed")
    
    async def send_error_response(self, websocket: WebSocketServerProtocol, error_message: str):
        """Send an error response to the client."""
        await self.send_error(websocket, "processing_error", error_message)

    async def process_with_streaming_tts(self, text: str, websocket: WebSocketServerProtocol, 
                                       response_id: str, item_id: str, 
                                       client_preferences: Dict[str, Any] = None) -> None:
        """
        Process text-to-speech with real-time streaming output.
        Generates and sends audio chunks as they are synthesized for minimal latency.
        """
        client_preferences = client_preferences or {}
        voice = client_preferences.get('voice', 'alloy')
        output_format = client_preferences.get('output_audio_format', 'pcm16')
        speed = client_preferences.get('speed', 1.0)
        
        # Validate voice parameter for streaming TTS
        valid_openai_voices = {'nova', 'shimmer', 'echo', 'onyx', 'fable', 'alloy', 'ash', 'sage', 'coral'}
        if voice not in valid_openai_voices:
            logger.warning(f"Invalid voice '{voice}' for streaming TTS, using 'alloy' as fallback")
            voice = 'alloy'
        
        # Ensure speed is not None
        if speed is None:
            speed = 1.0
        
        logger.info(f"🎵 Starting streaming TTS for: '{text[:50]}...' with voice '{voice}'")
        
        try:
            # Send initial audio content part
            await self.send_event(websocket, {
                "event_id": self.generate_event_id(),
                "type": "response.content_part.added",
                "response_id": response_id,
                "item_id": item_id,
                "output_index": 0,
                "content_index": 0,
                "part": {
                    "type": "audio",
                    "audio": ""
                }
            })
            
            # Generate audio in chunks for streaming
            async for audio_chunk in self._generate_streaming_tts_chunks(text, voice, speed, output_format):
                if audio_chunk:
                    encoded_chunk = base64.b64encode(audio_chunk).decode()
                    
                    # Send audio delta
                    await self.send_event(websocket, {
                        "event_id": self.generate_event_id(),
                        "type": "response.audio.delta",
                        "response_id": response_id,
                        "item_id": item_id,
                        "output_index": 0,
                        "content_index": 0,
                        "delta": encoded_chunk
                    })
                    
                    # Small delay between chunks for realistic streaming (reduced from duplicate delays)
                    await asyncio.sleep(streaming_config.response_delay_ms / 1000.0)
            
            # Send transcript
            await self.send_event(websocket, {
                "event_id": self.generate_event_id(),
                "type": "response.audio.transcript.delta",
                "response_id": response_id,
                "item_id": item_id,
                "output_index": 0,
                "content_index": 0,
                "delta": text
            })
            
            await self.send_event(websocket, {
                "event_id": self.generate_event_id(),
                "type": "response.audio.transcript.done",
                "response_id": response_id,
                "item_id": item_id,
                "output_index": 0,
                "content_index": 0,
                "transcript": text
            })
            
            # Finish audio
            await self.send_event(websocket, {
                "event_id": self.generate_event_id(),
                "type": "response.audio.done",
                "response_id": response_id,
                "item_id": item_id,
                "output_index": 0,
                "content_index": 0
            })
            
            logger.info("✅ Streaming TTS completed")
            
        except Exception as e:
            logger.error(f"Streaming TTS error: {e}")
            # Send error response
            await self.send_error_response(websocket, f"TTS streaming error: {str(e)}")

    async def _generate_streaming_tts_chunks(self, text: str, voice: str = 'alloy', 
                                          speed: float = 1.0, output_format: str = 'pcm16'):
        """
        Generate TTS audio in real-time chunks for streaming.
        Yields audio chunks as they are generated.
        """
        try:
            # For sentence-based streaming, split text into sentences
            sentences = self._split_text_into_sentences(text)
            
            for sentence in sentences:
                if sentence.strip():
                    logger.debug(f"🎵 Generating TTS for sentence: '{sentence[:30]}...'")
                    
                    # Generate audio for this sentence
                    sentence_audio = await self._synthesize_streaming_tts(sentence, voice, speed, output_format)
                    
                    # Split sentence audio into smaller chunks for streaming
                    chunk_size = streaming_config.audio_chunk_size  # From config
                    
                    for i in range(0, len(sentence_audio), chunk_size):
                        chunk = sentence_audio[i:i + chunk_size]
                        yield chunk
                        
                        # Minimal yield to allow other operations - reduced from 1ms to 0.1ms
                        await asyncio.sleep(0.0001)  # 0.1ms yield
            
        except Exception as e:
            logger.error(f"Error generating streaming TTS chunks: {e}")
            # Yield a small chunk of silence as fallback
            fallback_chunk = b'\x00' * (streaming_config.audio_chunk_size)
            yield fallback_chunk

    def _split_text_into_sentences(self, text: str) -> list:
        """
        Split text into sentences for streaming TTS.
        Uses simple sentence boundary detection.
        """
        import re
        
        # Simple sentence splitting on common punctuation
        sentences = re.split(r'[.!?]+', text)
        
        # Clean up sentences and add back punctuation
        clean_sentences = []
        for i, sentence in enumerate(sentences):
            sentence = sentence.strip()
            if sentence:
                # Add back punctuation for natural speech
                if i < len(sentences) - 1:  # Not the last sentence
                    sentence += '.'
                clean_sentences.append(sentence)
        
        # If no sentences found, return the original text
        if not clean_sentences:
            clean_sentences = [text]
        
        return clean_sentences


def main():
    """Run the production realtime server."""
    print("🚀 Production Realtime AI Server")
    print("=" * 40)
    print("Complete ASR → LLM → TTS Pipeline")
    print()
    print("Features:")
    print("✅ Audio buffer management")
    print("✅ get_committed_audio_buffer() integration")
    print("✅ ASR processing pipeline")
    print("✅ LLM response generation")
    print("✅ TTS audio synthesis")
    print("✅ Streaming audio responses")
    print("✅ Debug audio saving")
    print("✅ Error handling")
    print()
    print("Audio files will be saved as:")
    print("  received_audio_<item_id>.wav")
    print()
    print("Ready for your ASR/LLM/TTS integration!")
    print("=" * 40)
    
    # Create and start the production server
    # Use "0.0.0.0" to listen on all network interfaces so Raspberry Pi can connect
    server = ProductionRealtimeServer(
        host="0.0.0.0", 
        port=8765,
        save_debug_audio=True
    )
    
    try:
        server.start_server()
        
        print(f"🎤 Server running on 0.0.0.0:8765")
        print("Server accessible from Raspberry Pi at: <YOUR_PC_IP>:8765")
        print("Test with: python websocket_client_test.py")
        print("Press Ctrl+C to stop...")
        
        # Keep running
        import time


        while True:
            time.sleep(1)
            
    except KeyboardInterrupt:
        print("\n🛑 Stopping server...")
    except Exception as e:
        print(f"❌ Error: {e}")
        logger.exception("Server error")
    finally:
        server.stop_server()
        print("✅ Server stopped")


if __name__ == "__main__":
    main()
