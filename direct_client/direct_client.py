#!/usr/bin/env python3
"""
Direct AI Client
===============

Raspberry Pi client that directly communicates with OpenAI APIs
without needing a server intermediary.
"""

import asyncio
import numpy as np
import logging
from pathlib import Path
import os
import sys
import queue
import threading
from typing import Optional
import pyaudio

# Add src directory to Python path
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR.parent) not in sys.path:
    sys.path.append(str(SCRIPT_DIR.parent))

try:
    from src.client.audio_capture import AudioCapture, AudioCaptureEventHandler
    from src.client.audio_playback import AudioPlayer
    from src.client.raspberry_pi_config import get_raspberry_pi_audio_config
    from src.client.raspberry_pi_audio_factory import create_raspberry_pi_audio_player
    from src.client.vad import SileroVoiceActivityDetector
    from pi_client_config import get_ai_service_config, get_pi_identity
    from ai_service_client import AIServiceClient
    from src.common.colored_logging import setup_colored_logging, get_colored_logger
except ImportError as e:
    print(f"Import error: {e}")
    sys.exit(1)

# Setup logging
setup_colored_logging(level=logging.INFO)
logger = get_colored_logger(__name__)

class AudioCaptureHandler(AudioCaptureEventHandler):
    """Handles audio capture and processing."""
    
    def __init__(self, ai_client: AIServiceClient, audio_player: AudioPlayer):
        self.ai_client = ai_client
        self.audio_player = audio_player
        self.audio_buffer = bytearray()
        self.is_speaking = False
        self.lock = threading.Lock()
        self.speech_chunks = queue.Queue()
        # Don't create asyncio.Event here - create it in the async context
    
    def send_audio_data(self, audio_data: bytes):
        """Called when audio data is captured."""
        # For our direct client, we buffer the audio and process it when speech ends
        with self.lock:
            if self.is_speaking:
                self.audio_buffer.extend(audio_data)

    def on_speech_start(self):
        """Called when speech starts."""
        logger.info("🎤 Speech detected!")
        with self.lock:
            self.is_speaking = True
            self.audio_buffer.clear()  # Clear any old data

    def on_speech_end(self):
        """Called when speech ends."""
        logger.info("🎤 Speech ended")
        with self.lock:
            self.is_speaking = False
            if len(self.audio_buffer) > 0:
                self.speech_chunks.put(bytes(self.audio_buffer))
                self.audio_buffer.clear()

    def on_keyword_detected(self, result):
        """Called when a keyword is detected."""
        pass # Not using keyword detection in this client
    
    def on_audio_data(self, audio_data: bytes, vad_is_speech: bool):
        """Handle incoming audio data from audio capture callback.
        This method should do minimal processing since it's called from the audio thread.
        The main processing happens in send_audio_data, on_speech_start, and on_speech_end."""
        pass # Not needed - we use the AudioCaptureEventHandler interface instead

    async def process_speech(self):
        """Process detected speech segments."""
        while True:
            try:
                # Check for queued speech chunks (non-blocking)
                try:
                    audio_data = self.speech_chunks.get_nowait()
                    
                    if len(audio_data) < 1000:  # Skip very short utterances
                        logger.debug("Skipping short utterance")
                        continue
                    
                    # Process the complete interaction
                    logger.info("🔄 Processing speech...")
                    response_audio = await self.ai_client.process_complete_interaction(audio_data)
                    
                    if response_audio:
                        # Play response
                        logger.info("🔊 Playing response")
                        self.audio_player.enqueue_audio_data(response_audio)
                    
                except queue.Empty:
                    # No speech to process, sleep briefly
                    await asyncio.sleep(0.1)
                    
            except Exception as e:
                logger.error(f"Error processing speech: {e}")
                await asyncio.sleep(1)

async def test_ai_connection(ai_client: AIServiceClient) -> bool:
    """Test connection to the AI service."""
    print("\n🔗 Testing AI service connection...")
    try:
        # Try a small test request
        test_audio = bytes([0] * 1000)  # Small dummy audio packet
        await ai_client.process_complete_interaction(test_audio)
        print("✅ Connection successful!")
        return True
    except Exception as e:
        print(f"❌ Connection failed: {e}")
        print("Please check your network connection and AI service configuration.")
        return False

def main():
    """Main function to run the direct AI client."""
    try:
        # Get audio configuration
        audio_config = get_raspberry_pi_audio_config()
        pi_identity = get_pi_identity()
        
        # Initialize AI service client
        ai_config = get_ai_service_config()
        ai_client = AIServiceClient(ai_config)
        
        # Test connection before proceeding
        if not asyncio.run(test_ai_connection(ai_client)):
            return
        
        # Create audio player with proper configuration
        audio_player = create_raspberry_pi_audio_player(
            min_buffer_fill=1,  # Use 1 for single large chunks from TTS
            enable_wave_capture=False,
            sample_rate=24000
        )
        audio_player.start()
        
        # Initialize audio capture handler
        capture_handler = AudioCaptureHandler(ai_client, audio_player)

        # Configure VAD parameters
        vad_parameters = {
            "sample_rate": 24000,
            "chunk_size": 1024,
            "min_speech_duration": 0.3,
            "min_silence_duration": 1.0
        }
        
        # Initialize audio capture with built-in VAD
        audio_capture = AudioCapture(
            event_handler=capture_handler,
            input_device_index=audio_config["input_device_index"],
            channels=1,
            sample_rate=24000,
            frames_per_buffer=1024,
            vad_parameters=vad_parameters  # Pass VAD parameters directly to AudioCapture
        )
        
        print("\n🎙️  Direct AI Client")
        print("====================")
        print(f"Device: {pi_identity['device_name']}")
        print(f"Location: {pi_identity['location']}")
        print("\nReady for conversation! Start speaking...\n")
        
        # Start audio capture
        audio_capture.start()
        
        # Run the async event loop
        try:
            asyncio.run(capture_handler.process_speech())
        except KeyboardInterrupt:
            print("\n\nStopping...")
        finally:
            # Cleanup
            audio_capture.stop()
            audio_player.stop()
        
    except Exception as e:
        logger.error(f"Error in main: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
