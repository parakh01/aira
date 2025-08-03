#!/usr/bin/env python3
"""
Direct AI Client - Multi-Platform
==================================

Flexible AI client that supports different configurations for Raspberry Pi, Mac, and other platforms.
"""

import asyncio
import numpy as np
import logging
from pathlib import Path
import os
import sys
import queue
import threading
import time
from typing import Optional, Dict, Any
import pyaudio
import argparse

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
    from src.client.echo_cancellation import create_echo_canceller  # Add echo cancellation import
    from ai_service_client import AIServiceClient
    from src.common.colored_logging import setup_colored_logging, get_colored_logger
    from direct_event_handler import InterruptibleDirectEventHandler
    from direct_events import (
        SpeechStartedEvent, SpeechEndedEvent, ClientState
    )
except ImportError as e:
    print(f"Import error: {e}")
    sys.exit(1)

# Setup logging
setup_colored_logging(level=logging.INFO)
logger = get_colored_logger(__name__)

def import_client_config(client_type: str):
    """Import the appropriate client configuration based on client type."""
    try:
        if client_type == "pi" or client_type == "raspberry_pi":
            from pi_client_config import get_ai_service_config, get_pi_identity
            from pi_client_config import SAMPLE_RATE, INPUT_CHANNELS, OUTPUT_CHANNELS
            return get_ai_service_config, get_pi_identity, {
                'sample_rate': SAMPLE_RATE,
                'input_channels': INPUT_CHANNELS,
                'output_channels': OUTPUT_CHANNELS,
                'input_device_index': None,  # Use default input device for better compatibility
                'output_device_index': None,  # Use default output device for better compatibility
                'format': 'paInt16',
                'frames_per_buffer': 1024
            }
        elif client_type == "mac":
            from mac_client_config import get_ai_service_config, get_mac_identity, get_mac_audio_config
            audio_config = get_mac_audio_config()
            return get_ai_service_config, get_mac_identity, audio_config
        else:
            raise ValueError(f"Unsupported client type: {client_type}")
    except ImportError as e:
        print(f"Failed to import {client_type} client configuration: {e}")
        print(f"Make sure {client_type}_client_config.py exists and is properly configured.")
        sys.exit(1)

class AudioCaptureHandler(AudioCaptureEventHandler):
    """Handles audio capture and processing with configurable sample rate conversion and interruption support."""
    
    def __init__(self, ai_client: AIServiceClient, audio_player: AudioPlayer, audio_config: Dict[str, Any]):
        self.ai_client = ai_client
        self.audio_player = audio_player
        self.audio_config = audio_config
        self.audio_buffer = bytearray()
        self.is_speaking = False
        self.lock = threading.Lock()
        self.speech_chunks = queue.Queue()
        self._audio_capture = None  # Add reference for echo cancellation
        
        # Initialize event handler for interruption support
        self.event_handler = InterruptibleDirectEventHandler(ai_client, audio_player, audio_config)
        
        # Speech timing for event generation
        self.speech_start_time = None
        
        logger.info("🎛️ Audio Capture Handler with interruption support initialized")
    
    def set_audio_capture(self, audio_capture):
        """Set reference to audio capture for echo cancellation notifications."""
        self._audio_capture = audio_capture
        
    def notify_output_playing(self, is_playing: bool):
        """Notify audio capture about output playback state (for interruption support only)."""
        # Since echo cancellation is disabled, this only logs the playback state
        logger.debug(f"Audio playback state: output playing = {is_playing}")

    def send_audio_data(self, audio_data: bytes):
        """Called when audio data is captured."""
        # For our direct client, we buffer the audio and process it when speech ends
        with self.lock:
            if self.is_speaking:
                self.audio_buffer.extend(audio_data)
        
        # Optional: Add audio level debugging (uncomment for troubleshooting)
        # if len(audio_data) > 0:
        #     import numpy as np
        #     audio_array = np.frombuffer(audio_data, dtype=np.int16)
        #     if len(audio_array) > 0:
        #         rms = np.sqrt(np.mean(audio_array.astype(np.float32) ** 2))
        #         if rms > 50:  # Log if there's any reasonable audio level
        #             print(f"🎵 Audio level: {rms:.1f}")  # Use print for immediate feedback

    def on_speech_start(self):
        """Called when speech starts."""
        logger.info("🎤 Speech detected!")
        print("🎤 Speech detected - recording started!")  # User feedback
        self.speech_start_time = time.time()
        
        # Emit speech started event
        event = SpeechStartedEvent(audio_start_time=self.speech_start_time)
        self.event_handler.on_speech_started(event)
        
        # Enhanced debugging for interruption detection
        busy_state = self.event_handler._is_busy()
        with self.event_handler.lock:
            is_processing = self.event_handler.is_processing
            is_playing = self.event_handler.is_playing_response
            current_state = self.event_handler.current_state
            
        # Also check audio player state for comparison
        audio_player_playing = False
        echo_callback_playing = False
        try:
            if self.audio_player:
                audio_player_playing = self.audio_player.is_audio_playing()
            with self.event_handler.lock:
                echo_callback_playing = self.event_handler._audio_is_actively_playing
        except Exception as e:
            logger.debug(f"Error checking audio states: {e}")
            
        print(f"🔍 Interruption check: busy={busy_state}, processing={is_processing}, playing={is_playing}")
        print(f"🔍 State details: current_state={current_state}, audio_player={audio_player_playing}, echo_callback={echo_callback_playing}")
        
        if busy_state:
            print("🛑 Client is busy - should trigger interruption!")
        else:
            print("💤 Client is idle - normal speech processing")
        
        with self.lock:
            self.is_speaking = True
            self.audio_buffer.clear()  # Clear any old data

    def on_speech_end(self):
        """Called when speech ends."""
        logger.info("🎤 Speech ended")
        print("🎤 Speech ended - processing audio...")  # User feedback
        speech_end_time = time.time()
        duration_ms = (speech_end_time - self.speech_start_time) * 1000 if self.speech_start_time else 0
        
        with self.lock:
            self.is_speaking = False
            if len(self.audio_buffer) > 0:
                audio_data = bytes(self.audio_buffer)
                
                # Emit speech ended event
                event = SpeechEndedEvent(
                    audio_end_time=speech_end_time,
                    audio_data=audio_data,
                    duration_ms=duration_ms
                )
                self.event_handler.on_speech_ended(event)
                
                # Queue speech for processing
                self.speech_chunks.put(audio_data)
                self.audio_buffer.clear()

    def on_keyword_detected(self, result):
        """Called when a keyword is detected."""
        pass # Not using keyword detection in this client
    
    def on_audio_data(self, audio_data: bytes, vad_is_speech: bool):
        """Handle incoming audio data from audio capture callback."""
        pass # Not needed - we use the AudioCaptureEventHandler interface instead

    async def process_speech(self):
        """Process detected speech segments with interruption support."""
        min_audio_length = int(self.audio_config['sample_rate'] * 0.1)  # 0.1 seconds minimum
        
        while True:
            try:
                # Check for queued speech chunks (non-blocking)
                try:
                    audio_data = self.speech_chunks.get_nowait()
                    
                    if len(audio_data) < min_audio_length:  # Skip very short utterances
                        logger.debug("Skipping short utterance")
                        continue
                    
                    # Process the complete interaction with interruption support
                    logger.info("🔄 Processing speech with interruption support...")
                    response_audio = await self.event_handler.process_speech_with_interruption_support(audio_data)
                    
                    if response_audio:
                        # Start response playback with interruption monitoring
                        logger.info("🔊 Starting response playback")
                        self.event_handler.start_response_playback(response_audio)
                    else:
                        logger.info("🚫 Processing was interrupted or failed")
                    
                except queue.Empty:
                    # No speech to process, sleep briefly
                    await asyncio.sleep(0.1)
                    
            except Exception as e:
                logger.error(f"Error processing speech: {e}")
                await asyncio.sleep(1)

async def test_ai_connection(ai_client: AIServiceClient, audio_config: Dict[str, Any]) -> bool:
    """Test connection to the AI service."""
    print("\n🔗 Testing AI service connection...")
    try:
        # Try a small test request with the configured audio format
        sample_count = int(audio_config['sample_rate'] * 0.1)  # 0.1 seconds of audio
        test_audio = np.zeros(sample_count, dtype=np.int16)
        test_audio_bytes = test_audio.tobytes()
        await ai_client.process_complete_interaction(test_audio_bytes)
        print("✅ Connection successful!")
        return True
    except Exception as e:
        print(f"❌ Connection failed: {e}")
        print("Please check your network connection and AI service configuration.")
        return False

def auto_detect_audio_devices(audio_config: Dict[str, Any]):
    """Auto-detect audio devices if needed."""
    if audio_config.get('auto_detect_devices', False):
        try:
            pa = pyaudio.PyAudio()
            
            # Auto-detect input device
            if audio_config.get('input_device_index') is None:
                preferred_input = audio_config.get('preferred_input', '')
                for i in range(pa.get_device_count()):
                    device_info = pa.get_device_info_by_index(i)
                    if (device_info.get('maxInputChannels', 0) > 0 and 
                        preferred_input.lower() in device_info.get('name', '').lower()):
                        audio_config['input_device_index'] = i
                        break
            
            # Auto-detect output device
            if audio_config.get('output_device_index') is None:
                preferred_output = audio_config.get('preferred_output', '')
                for i in range(pa.get_device_count()):
                    device_info = pa.get_device_info_by_index(i)
                    if (device_info.get('maxOutputChannels', 0) > 0 and 
                        preferred_output.lower() in device_info.get('name', '').lower()):
                        audio_config['output_device_index'] = i
                        break
            
            pa.terminate()
            
        except Exception as e:
            logger.warning(f"Could not auto-detect audio devices: {e}")

def main():
    """Main function to run the direct AI client with configurable platform support."""
    parser = argparse.ArgumentParser(description='Direct AI Client - Multi-Platform')
    parser.add_argument('--client-type', 
                       choices=['pi', 'raspberry_pi', 'mac'], 
                       default='pi',
                       help='Client type/platform (pi, mac)')
    args = parser.parse_args()
    
    try:
        # Import the appropriate configuration
        get_ai_service_config, get_identity, audio_config = import_client_config(args.client_type)
        
        # Auto-detect audio devices if needed
        auto_detect_audio_devices(audio_config)
        
        # Get client identity
        client_identity = get_identity()
        
        # Initialize AI service client with the configured sample rate
        ai_config = get_ai_service_config()
        ai_client = AIServiceClient(ai_config, usb_sample_rate=audio_config['sample_rate'])
        
        # Test connection before proceeding
        if not asyncio.run(test_ai_connection(ai_client, audio_config)):
            return
        
        # Create audio player with the configured audio settings
        audio_player = create_raspberry_pi_audio_player(
            min_buffer_fill=1,  # Use 1 for single large chunks from TTS
            enable_wave_capture=False,
            sample_rate=audio_config['sample_rate'],
            output_device_index=audio_config.get('output_device_index')  # Use None for default
        )
        
        
        # Initialize audio capture handler
        capture_handler = AudioCaptureHandler(ai_client, audio_player, audio_config)
        
        # Add reference for VAD reset after interruption
        ai_client._audio_capture_handler = capture_handler

        # Configure VAD parameters - Balanced sensitivity (not too sensitive, not too restrictive)
        vad_parameters = {
            "sample_rate": audio_config['sample_rate'],
            "chunk_size": audio_config.get('frames_per_buffer', 1024),
            "window_duration": 1.3,      # Moderate window for noise estimation
            "silence_ratio": 2.1,        # Balanced sensitivity to speech vs silence
            "min_speech_duration": 0.5,  # Moderate speech duration to trigger
            "min_silence_duration": 1.1, # Moderate silence to end
            "threshold": 0.5             # Moderate threshold - not too sensitive
        }
        
        # Initialize audio capture with the configured settings
        audio_capture = AudioCapture(
            event_handler=capture_handler,
            input_device_index=audio_config.get('input_device_index', None),  # Use None (default) if not specified
            channels=audio_config['input_channels'],
            sample_rate=audio_config['sample_rate'],
            frames_per_buffer=audio_config.get('frames_per_buffer', 1024),
            vad_parameters=vad_parameters,
            enable_echo_cancellation=False,  # Disabled echo cancellation
            echo_cancellation_type="simple"
        )
        
        # Connect audio capture and event handler
        capture_handler.set_audio_capture(audio_capture)
        
        # Simple audio playback callback for interruption support only
        def on_playback_state_change(is_playing: bool):
            # Notify the interruption event handler about playback state
            if hasattr(capture_handler, 'event_handler') and capture_handler.event_handler:
                with capture_handler.event_handler.lock:
                    capture_handler.event_handler._audio_is_actively_playing = is_playing
                logger.debug(f"Notifying interruption handler: audio playing = {is_playing}")
        
        audio_player.set_echo_cancellation_callback(on_playback_state_change)
        logger.debug("Audio playback callback connected for interruption support")
        
        # Connect audio capture to handler
        capture_handler.set_audio_capture(audio_capture)

        print(f"\n🎙️  Direct AI Client - {args.client_type.upper()}")
        print("=" * 50)
        print(f"Device: {client_identity['device_name']}")
        print(f"Location: {client_identity['location']}")
        print(f"Audio Input: Device {audio_config.get('input_device_index', 'auto')} @ {audio_config['sample_rate']}Hz")
        print(f"Audio Output: Device {audio_config.get('output_device_index', 'auto')} @ {audio_config['sample_rate']}Hz")
        print(f"OpenAI API Rate: 24000Hz (with resampling)")
        print(f"Input: {audio_config['input_channels']} channel(s)")
        print(f"Output: {audio_config['output_channels']} channel(s)")
        print(f"Echo Cancellation: Disabled")
        print(f"Interruption Support: Enabled (event-based)")
        print(f"VAD Settings: {vad_parameters['min_speech_duration']}s speech, {vad_parameters['min_silence_duration']}s silence")
        print("\nReady for conversation! Start speaking...")
        print("💡 You can interrupt the assistant while it's speaking or processing")
        print("🎯 VAD requires 0.5s of speech to activate, 1.1s of silence to stop (balanced sensitivity)")
        print()
        
        # Start audio capture
        audio_player.start()
        audio_capture.start()
        
        # Start the async speech processing in a separate task
        import threading
        
        # Create and start the async processing in a background thread
        async_loop = asyncio.new_event_loop()
        
        def run_async_processor():
            asyncio.set_event_loop(async_loop)
            async_loop.run_until_complete(capture_handler.process_speech())
        
        async_thread = threading.Thread(target=run_async_processor, daemon=True)
        async_thread.start()
        
        # Use the same event loop pattern as main_client to avoid blocking audio capture
        stop_event = threading.Event()
        try:
            while not stop_event.is_set():
                try:
                    stop_event.wait(timeout=0.1)
                except KeyboardInterrupt:
                    print("\n\nStopping...")
                    break
        finally:
            # Cleanup
            stop_event.set()
            
            # Stop audio systems first to prevent new audio processing
            print("Stopping audio systems...")
            audio_capture.stop()
            audio_player.stop()
            
            # Stop the async loop gracefully
            print("Stopping async processing...")
            try:
                if async_loop and not async_loop.is_closed():
                    # Cancel all pending tasks in the loop
                    pending_tasks = asyncio.all_tasks(async_loop)
                    for task in pending_tasks:
                        task.cancel()
                    
                    # Signal the loop to stop
                    async_loop.call_soon_threadsafe(async_loop.stop)
                    
                    # Wait for the thread to finish with timeout
                    async_thread.join(timeout=2.0)
                    if async_thread.is_alive():
                        print("Warning: Async thread did not stop within timeout")
                    else:
                        print("Async processing stopped successfully")
            except Exception as e:
                print(f"Error stopping async loop: {e}")
            
            print("Cleanup complete")
        
    except Exception as e:
        logger.error(f"Error in main: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
