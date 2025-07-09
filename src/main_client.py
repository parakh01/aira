import logging
import base64
import os, json
from typing import Any, Dict
import threading
from pathlib import Path
import sys

# Add the parent directory to the path so we can import from src
sys.path.append(str(Path(__file__).parent.parent))
from pathlib import Path
import sys

# Add the parent directory to the path so we can import from src
sys.path.append(str(Path(__file__).parent.parent))

from src.client.audio_playback import AudioPlayer
from src.client.audio_capture import AudioCapture, AudioCaptureEventHandler
from src.common.realtime_ai_events import *
from src.client.realtime_ai_event_handler import RealtimeAIEventHandler, MyRealtimeEventHandler
from src.client.realtime_ai_client import RealtimeAIClient
from src.options.audio_stream_options import AudioStreamOptions
from src.options.realtime_ai_options import RealtimeAIOptions
from src.options.streaming_config import streaming_config, get_low_latency_config
from src.client.audio_capture_event_handler import MyAudioCaptureEventHandler


from src.client.raspberry_pi_audio_factory import create_raspberry_pi_audio_capture, create_raspberry_pi_audio_player
from src.client.client_identity import create_raspberry_pi_identity, create_realtime_options_with_identity
from src.client.pi_client_config import get_server_config, get_pi_identity, print_connection_info


audio_player = create_raspberry_pi_audio_player(
    min_buffer_fill=3,
    enable_wave_capture=False
)


logging_level = logging.INFO  # Set the logging level to INFO for detailed output
# Setup colored logging
from src.common.colored_logging import setup_colored_logging, get_colored_logger

setup_colored_logging(level=logging_level)

# Specific loggers for mentioned packages
logging.getLogger("stt.audio_capture").setLevel(logging_level)
logging.getLogger("tts.audio_playback").setLevel(logging_level)
logging.getLogger("utils.vad").setLevel(logging_level)
logging.getLogger("realtime_ai").setLevel(logging_level)

# Root logger for general logging
logger = get_colored_logger(__name__, logging_level)

SCRIPT_DIR = Path(__file__).resolve().parent
RESOURCES_DIR = SCRIPT_DIR / "client/resources"

def get_openai_configuration():
    # The Azure endpoint shall be in the format: "wss://<service-name>.openai.azure.com/openai/realtime"
    azure_endpoint = os.getenv("AZURE_OPENAI_ENDPOINT")
    api_key = None
    azure_api_version = None
    return None, None, None

    if not azure_endpoint:
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            logger.error("OpenAI API key not found. Please set the OPENAI_API_KEY environment variable.")
            return None, None, None
    else:
        api_key = os.getenv("AZURE_OPENAI_API_KEY")
        azure_api_version = os.getenv("AZURE_OPENAI_API_VERSION", "2024-10-01-preview")

        if not api_key or not azure_endpoint or not azure_api_version:
            logger.error("Please set the AZURE_OPENAI_API_KEY, AZURE_OPENAI_ENDPOINT, and AZURE_OPENAI_API_VERSION environment variables.")
            return None, None, None

    return azure_endpoint, api_key, azure_api_version

def main():
    """
    Main function to initialize and run the audio processing and realtime client asynchronously.
    """
    client = None
    audio_player = None
    audio_capture = None

    try:
        logger.debug("Starting main function")

        # We're using local server, no need for OpenAI/Azure configuration
        logger.debug("Using local server configuration (localhost:8765)")

        # Initialize AudioPlayer with proper configuration for realtime audio
        logger.debug("Initializing AudioPlayer")
        # audio_player = AudioPlayer(
        #     enable_wave_capture=False, 
        #     sample_rate=24000,  # Match server's output format
        #     min_buffer_fill=2   # Reduce latency with smaller buffer
        # )
        audio_player = create_raspberry_pi_audio_player(
            min_buffer_fill=2,
            enable_wave_capture=False,
            sample_rate=24000
        )
        logger.debug("AudioPlayer initialized")

        # Initialize RealtimeAIClient with MyRealtimeEventHandler to handle events
        logger.debug("Initializing event handler")
        # Print connection information
        print_connection_info()
        
        # Get server configuration for connecting to PC
        server_config = get_server_config()
        pi_identity = get_pi_identity()
        
        event_handler = MyRealtimeEventHandler(audio_player=audio_player, functions=None)

        instructions = "You are a helpful assistant. Respond concisely. If user asks to tell story, tell story very shortly."

        # Use Raspberry Pi identity from config
        identity_config = create_raspberry_pi_identity(
            user_id=pi_identity["user_id"],
            location=pi_identity["location"],
            custom_name=pi_identity["device_name"]
        )
        print("Client Identity:")
        for key, value in identity_config.items():
            print(f"  {key}: {value}")

        # Create options configured for PC SERVER (not OpenAI/Azure)
        base_options = RealtimeAIOptions(
            api_key="dummy_key_for_local_server",  # Local server doesn't need real API key
            model="gpt-4.1-mini-2025-04-14",
            modalities=["audio", "text"],
            instructions=instructions,
            turn_detection=None,
            tools=None,
            tool_choice="auto",
            temperature=0.8,
            voice="nova",  # Fixed: Changed from "ballad" to valid OpenAI voice
            use_local_server=server_config["use_local_server"],  # CONNECT TO PC SERVER
            local_server_host=server_config["host"],              # Your PC's IP address
            local_server_port=server_config["port"]               # Default port 8765
        )
        
        options = create_realtime_options_with_identity(base_options, identity_config)
        

        stream_options = AudioStreamOptions(
            sample_rate=24000,
            channels=1,
            bytes_per_sample=2
        )
        
        logger.debug("Initializing RealtimeAIClient")
        client = RealtimeAIClient(options, stream_options, event_handler)
        event_handler.set_client(client)
        logger.debug("Starting client")
        client.start()
        logger.debug("Client started")

        logger.debug("Initializing audio capture event handler")
        audio_capture_event_handler = MyAudioCaptureEventHandler(
            client=client,
            event_handler=event_handler
        )

        # Set local VAD parameters depending on the VAD model used
        if USE_SILERO_VAD_MODEL:
            logger.info("Using Silero VAD...")
            vad_parameters = {
                "sample_rate": 24000,
                "chunk_size": 1024,
                "window_size_samples": 512,
                "threshold": 0.6,
                "min_speech_duration": 0.3,
                "min_silence_duration": 2.0,  # Increased from 1.0 to 2.0 seconds
                "model_path": str(RESOURCES_DIR / "silero_vad.onnx")
            }
        else:
            logger.info("Using VoiceActivityDetector...")
            vad_parameters = {
                "sample_rate": 24000,
                "chunk_size": 1024,
                "window_duration": 1.5,
                "silence_ratio": 1.5,
                "min_speech_duration": 0.3,
                "min_silence_duration": 2.0  # Increased from 1.0 to 2.0 seconds
            }

        logger.debug(f"VAD parameters: {vad_parameters}")

        # Check if keyword model file exists
        keyword_model_path = str(RESOURCES_DIR / "kws.table")
        logger.debug(f"Keyword model path: {keyword_model_path}")
        logger.debug(f"Keyword model exists: {os.path.exists(keyword_model_path)}")

        # Initialize AudioCapture with low-latency configuration
        logger.debug("Initializing AudioCapture with low-latency config")
        low_latency_config = get_low_latency_config()
        # audio_capture = AudioCapture(
        #     event_handler=audio_capture_event_handler,
        #     sample_rate=24000,
        #     channels=1,
        #     frames_per_buffer=1024,
        #     buffer_duration_sec=low_latency_config.buffer_duration_sec,
        #     cross_fade_duration_ms=20,
        #     vad_parameters=vad_parameters,
        #     enable_wave_capture=True,
        #     streaming_mode=True,  # Enable streaming mode for low latency
        #     config=low_latency_config,  # Use low-latency configuration
        #     # keyword_model_file=keyword_model_path,
        # )
        # Raspberry Pi specific initialization
        audio_capture = create_raspberry_pi_audio_capture(
            event_handler=audio_capture_event_handler,
            vad_parameters=vad_parameters,
            enable_wave_capture=True,
            streaming_mode=True, # Enable streaming mode for low latency
            sample_rate=24000,
            channels=1,
            frames_per_buffer=1024,
            buffer_duration_sec=low_latency_config.buffer_duration_sec,
            cross_fade_duration_ms=20,
            config=low_latency_config,
            enable_echo_cancellation=True,  # Enable echo cancellation
            echo_cancellation_type="simple"  # Use simple echo cancellation
        )
        logger.debug("AudioCapture initialized")

        # Connect audio capture and event handler for echo cancellation
        audio_capture_event_handler.set_audio_capture(audio_capture)
        
        # Set up echo cancellation callback from audio player
        def on_playback_state_change(is_playing: bool):
            audio_capture_event_handler.notify_output_playing(is_playing)
        
        audio_player.set_echo_cancellation_callback(on_playback_state_change)
        logger.debug("Echo cancellation pipeline connected")

        logger.info("Recording... Press Ctrl+C to stop.")
        logger.debug("Starting audio player")
        audio_player.start()
        logger.debug("Starting audio capture")
        audio_capture.start()
        logger.debug("Both audio systems started")

        # Loop to ensure keyboard interrupt is caught correctly
        stop_event = threading.Event()
        while not stop_event.is_set():
            try:
                stop_event.wait(timeout=0.1)
            except KeyboardInterrupt:
                logger.info("Recording stopped by user.")
                audio_capture.stop()
                audio_player.stop()

                if audio_player:
                    audio_player.close()
                if audio_capture:
                    audio_capture.close()
                stop_event.set()

    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        import traceback
        logger.error(f"Traceback: {traceback.format_exc()}")

    finally:
        if client:
            try:
                logger.info("Stopping client...")
                client.stop()
            except Exception as e:
                logger.error(f"Error during client shutdown: {e}")

if __name__ == "__main__":
    USE_SILERO_VAD_MODEL = True
    main()
