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
from src.server_calls import call_whisper_client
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
        """Example: OpenAI Whisper transcription with client preferences."""
        client_preferences = client_preferences or {}

        # Use client preferences for ASR processing
        input_format = client_preferences.get('input_audio_format', 'pcm16')
        model_name = client_preferences.get('asr_model', None) or 'gpt-4o-mini-transcribe'
        language = client_preferences.get('language', None) or 'en'
        
        logger.debug(f"ASR preferences - Model: {model_name}, Format: {input_format}, Language: {language}")
        
        try:
            # Convert PCM to WAV for Whisper
            wav_bytes = pcm_to_wav_bytes(audio_bytes, sample_rate=24000)
            
            # Create temporary file for Whisper
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as temp_file:
                temp_filename = temp_file.name
                temp_file.write(wav_bytes)
            
            # Call Whisper
            transcription = call_whisper_client(temp_filename)

            # TODO use transcription for detecting if it matches a pattern such as turn on music
            
            # Clean up temp file
            os.unlink(temp_filename)
            
            return transcription
            
        except Exception as e:
            logger.error(f"Whisper transcription error: {e}")
            return "Transcription failed"
    
    async def process_with_llm(self, text: str, client_preferences: Dict[str, Any] = None, websocket: WebSocketServerProtocol = None) -> str:
        """
        Process transcribed text with LLM.
        Now includes input validation based on user profile.
        """
        client_preferences = client_preferences or {}
        logger.info(f"🧠 Processing with LLM: '{text}'")

        # Step 1: Input Validation
        if websocket:
            try:
                input_validator = self.get_input_validator_for_client(websocket)
                is_valid = input_validator.validate_user_text(text)
                
                if not is_valid:
                    logger.warning(f"🛡️  Input validation failed for: '{text}'")
                    return "I'm sorry, but I can't help with that request. Let's talk about something fun and safe instead!"
                else:
                    logger.info(f"🛡️  Input validation passed for: '{text}'")
            except Exception as e:
                logger.error(f"🛡️  Input validation error: {e}")
                # Continue with processing if validation fails to avoid breaking the system
        
        # Use client preferences for LLM processing
        model = client_preferences.get('model', 'gpt-4o-realtime-preview')
        temperature = client_preferences.get('temperature', 0.8)
        instructions = client_preferences.get('instructions', 'You are a helpful assistant.')
        max_tokens = client_preferences.get('max_response_output_tokens', 4096)
        
        logger.debug(f"LLM preferences - Model: {model}, Temperature: {temperature}, Max tokens: {max_tokens}")
        logger.debug(f"Instructions: {instructions}")

        # TODO: Replace with actual LLM implementation
        
        # Option 1: OpenAI GPT
        # return await self.openai_chat_completion(text, model=model, temperature=temperature, instructions=instructions)
        
        # Option 2: Anthropic Claude
        # return await self.anthropic_completion(text)
        
        # Option 3: Local model (Ollama, etc.)
        # return await self.local_llm_completion(text)
        
        # Mock implementation
        await asyncio.sleep(0.2)  # Simulate processing time
        response = f"I understand you said: '{text}'. How can I help you with that? (Using {model} with temperature {temperature})"
        logger.info(f"🧠 Mock LLM response: {response}")
        return response
    
    async def process_with_tts(self, text: str, client_preferences: Dict[str, Any] = None) -> bytes:
        """
        Convert text to speech with TTS.
        Now uses local TTS instead of API calls.
        """
        client_preferences = client_preferences or {}
        logger.info(f"🔊 Converting to speech: '{text}'")
        
        # Use client preferences for TTS processing
        voice = client_preferences.get('voice', 'alloy')
        output_format = client_preferences.get('output_audio_format', 'pcm16')
        speed = client_preferences.get('speed', 1.0)
        
        logger.debug(f"TTS preferences - Voice: {voice}, Format: {output_format}, Speed: {speed}")
        
        # Use basic TTS engine
        if True: # TODO - replace with actual condition to check if TTS engine is available
        # if self.tts_engine:
            try:
                # Example: Read audio from a file for testing/demo purposes
                from scipy.io import wavfile
                samplerate, audio_bytes = wavfile.read('/Users/parakh/aira/src/server/file_example_WAV_1MG.wav')
                logging.info(f"🔊 Read {len(audio_bytes)} bytes from test audio file with sample rate {samplerate}")
                # with open("/Users/parakh/aira/src/server/file_example_WAV_1MG.wav", "rb") as f:
                #     audio_bytes = f.read()
                # audio_bytes = await self.tts_engine.text_to_audio_bytes(text, voice=voice, format=output_format, speed=speed)
                if audio_bytes is not None:
                    logger.info(f"🔊 Generated {len(audio_bytes)} bytes of audio using voice '{voice}'")
                    return audio_bytes
                else:
                    logger.warning("TTS returned empty audio, falling back to mock")
            except Exception as e:
                logger.error(f"TTS error: {e}, falling back to mock")
        
        # Fallback to mock implementation
        await asyncio.sleep(0.1)  # Simulate processing time
        
        # Generate mock audio (silence) proportional to text length
        words = len(text.split())
        duration_seconds = max(1, words * 0.3)  # ~0.3 seconds per word
        samples = int(24000 * duration_seconds)  # 24kHz sample rate
        mock_audio = b'\x00' * (samples * 2)  # 16-bit silence
        
        logger.info(f"🔊 Generated {len(mock_audio)} bytes of mock audio ({duration_seconds}s) using voice '{voice}'")
        return mock_audio
    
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
            
            # Small delay to simulate realistic streaming - use config
            await asyncio.sleep(streaming_config.response_delay_ms / 1000.0)
        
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
    server = ProductionRealtimeServer(
        host="localhost", 
        port=8765,
        save_debug_audio=True
    )
    
    try:
        server.start_server()
        
        print(f"🎤 Server running on localhost:8765")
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
