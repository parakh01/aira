import logging
import base64
import os, json
from typing import Any, Dict
import threading
from pathlib import Path
import sys

# Add the parent directory to the path so we can import from src
sys.path.append(str(Path(__file__).parent.parent))

from src.client.audio_playback import AudioPlayer
from src.client.audio_capture import AudioCapture, AudioCaptureEventHandler
from src.common.realtime_ai_events import *
from src.client.realtime_ai_event_handler import RealtimeAIEventHandler
from src.client.realtime_ai_client import RealtimeAIClient
from src.options.audio_stream_options import AudioStreamOptions
from src.options.realtime_ai_options import RealtimeAIOptions
from src.options.streaming_config import streaming_config, get_low_latency_config



from src.client.raspberry_pi_audio_factory import create_raspberry_pi_audio_capture, create_raspberry_pi_audio_player


audio_player = create_raspberry_pi_audio_player(
    min_buffer_fill=3,
    enable_wave_capture=False
)


logging_level = logging.INFO  # Set the logging level to DEBUG for detailed output
# Configure logging - CHANGED TO DEBUG
logging.basicConfig(
    level=logging_level,  # Changed from INFO to DEBUG
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler()]  # Streaming logs to the console
)

# Specific loggers for mentioned packages - CHANGED TO DEBUG
logging.getLogger("stt.audio_capture").setLevel(logging_level)  # Changed from ERROR to DEBUG
logging.getLogger("tts.audio_playback").setLevel(logging_level)  # Changed from ERROR to DEBUG
logging.getLogger("utils.vad").setLevel(logging_level)  # Changed from ERROR to DEBUG
logging.getLogger("realtime_ai").setLevel(logging_level)


# Root logger for general logging
logger = logging.getLogger()

SCRIPT_DIR = Path(__file__).resolve().parent
RESOURCES_DIR = SCRIPT_DIR / "client/resources"


# replace the client functionality with your actual RealtimeAIClient implementation
class MyAudioCaptureEventHandler(AudioCaptureEventHandler):
    def __init__(self, client: RealtimeAIClient, event_handler: "MyRealtimeEventHandler"):
        """
        Initializes the event handler.
        
        :param client: Instance of RealtimeClient.
        :param event_handler: Instance of MyRealtimeEventHandler.
        """
        self._client = client
        self._event_handler = event_handler
        
        # DEBUG: Add initialization logging
        # logger.debug(f"MyAudioCaptureEventHandler initialized with state: {self._state}")
        logger.debug(f"Client type: {type(client)}")
        logger.debug(f"Event handler type: {type(event_handler)}")

    def send_audio_data(self, audio_data: bytes):
        """
        Sends audio data to the RealtimeClient.

        :param audio_data: Raw audio data in bytes.
        """
        # logger.debug(f"send_audio_data called - State: {self._state}, Audio data length: {len(audio_data) if audio_data else 0}")
        logger.debug("Sending audio data to the client.")
        self._client.send_audio(audio_data)
        
    def on_speech_start(self):
        """
        Handles actions to perform when speech starts.
        """
        logger.info("Local VAD: User speech started")
        if (self._client.options.turn_detection is None and
            self._event_handler.is_audio_playing()):
            logger.info("User started speaking while assistant is responding; interrupting the assistant's response.")
            self._client.clear_input_audio_buffer()
            self._client.cancel_response()
            self._event_handler.audio_player.drain_and_restart()

    def on_speech_end(self):
        """
        Handles actions to perform when speech ends.
        """
        logger.info("Local VAD: User speech ended")

        if self._client.options.turn_detection is None:
            logger.debug("Using local VAD; requesting the client to generate a response after speech ends.")
            # Smaller delay for streaming mode since audio is already being processed
            import time
            time.sleep(0.05)  # Reduced to 50ms for streaming
            self._client.generate_response()
        
    def on_keyword_detected(self, result):
        pass


class MyRealtimeEventHandler(RealtimeAIEventHandler):
    def __init__(self, audio_player: AudioPlayer, functions: Any = None):
        super().__init__()
        self._audio_player = audio_player
        self._functions = functions
        self._current_item_id = None
        self._current_audio_content_index = None
        self._call_id_to_function_name = {}
        self._lock = threading.Lock()
        self._client = None
        self._function_processing = False
        
        # DEBUG: Add initialization logging
        logger.debug(f"MyRealtimeEventHandler initialized")
        logger.debug(f"Audio player type: {type(audio_player)}")

    @property
    def audio_player(self):
        return self._audio_player

    def get_current_conversation_item_id(self):
        return self._current_item_id
    
    def get_current_audio_content_id(self):
        return self._current_audio_content_index
    
    def is_audio_playing(self):
        is_playing = self._audio_player.is_audio_playing()
        logger.debug(f"is_audio_playing: {is_playing}")
        return is_playing
    
    def is_function_processing(self):
        logger.debug(f"is_function_processing: {self._function_processing}")
        return self._function_processing
    
    def set_client(self, client: RealtimeAIClient):
        logger.debug(f"Setting client: {type(client)}")
        self._client = client

    def on_error(self, event: ErrorEvent):
        logger.error(f"Error occurred: {event.error.message}")

    def on_input_audio_buffer_speech_stopped(self, event: InputAudioBufferSpeechStopped):
        logger.info(f"Server VAD: Speech stopped at {event.audio_end_ms}ms, Item ID: {event.item_id}")

    # def on_input_audio_buffer_cleared(self, event: InputAudioBufferCleared):
    #     logger.info("Input audio buffer cleared.")

    # def on_reconnected(self, event: ReconnectedEvent):
    #     logger.info("Reconnected...")

    def on_input_audio_buffer_committed(self, event: InputAudioBufferCommitted):
        logger.debug(f"Audio Buffer Committed: {event.item_id}")

    def on_conversation_item_created(self, event: ConversationItemCreated):
        logger.debug(f"New Conversation Item: {event.item}")
        
        # Check if this is a partial transcription update during streaming
        if event.item and event.item.get("status") == "in_progress":
            content = event.item.get("content", [])
            if content and content[0].get("type") == "input_text":
                text = content[0].get("text", "")
                if text:
                    print(f"\r🎤 [Streaming] {text}", end="", flush=True)

    def on_response_created(self, event: ResponseCreated):
        logger.debug(f"Response Created: {event.response}")
        # Clear audio buffer when a new response starts to prevent mixing
        logger.info("🧹 Clearing audio buffer for new response")
        self._audio_player.clear_buffer_completely()

    def on_response_content_part_added(self, event: ResponseContentPartAdded):
        logger.debug(f"New Part Added: {event.part}")
        # If this is an audio part, ensure we're ready for new audio
        if event.part and event.part.get("type") == "audio":
            logger.info("🎵 Audio content part added - preparing for new audio stream")
            self._audio_player.clear_buffer_completely()

    def on_response_audio_delta(self, event: ResponseAudioDelta):
        logger.debug(f"Received audio delta for Response ID {event.response_id}, Item ID {event.item_id}, Content Index {event.content_index}")
        self._current_item_id = event.item_id
        self._current_audio_content_index = event.content_index
        self.handle_audio_delta(event)

    def on_response_audio_transcript_delta(self, event: ResponseAudioTranscriptDelta):
        logger.info(f"Assistant transcription delta: {event.delta}")

    def on_rate_limits_updated(self, event: RateLimitsUpdated):
        for rate in event.rate_limits:
            logger.debug(f"Rate Limit: {rate.name}, Remaining: {rate.remaining}")

    def on_conversation_item_input_audio_transcription_completed(self, event: ConversationItemInputAudioTranscriptionCompleted):
        # Final transcription - clear the streaming line and show complete result
        print(f"\n✅ Final transcription: {event.transcript}")
        logger.info(f"User transcription complete: {event.transcript}")

    def on_response_audio_done(self, event: ResponseAudioDone):
        logger.debug(f"Audio done for response ID {event.response_id}, item ID {event.item_id}")
        # Optional: Signal that this response's audio is complete
        logger.info("🎵 Response audio stream completed")

    def on_response_audio_transcript_done(self, event: ResponseAudioTranscriptDone):
        logger.debug(f"Audio transcript done: '{event.transcript}' for response ID {event.response_id}")

    def on_response_content_part_done(self, event: ResponseContentPartDone):
        part_type = event.part.get("type")
        part_text = event.part.get("text", "")
        logger.debug(f"Content part done: '{part_text}' of type '{part_type}' for response ID {event.response_id}")

    def on_response_output_item_done(self, event: ResponseOutputItemDone):
        item_content = event.item.get("content", [])
        if item_content:
            for item in item_content:
                if item.get("type") == "audio":
                    transcript = item.get("transcript")
                    if transcript:
                        logger.info(f"Assistant transcription complete: {transcript}")

    def on_response_done(self, event: ResponseDone):
        logger.debug(f"Assistant's response completed with status '{event.response.get('status')}' and ID '{event.response.get('id')}'")

    def on_session_created(self, event: SessionCreated):
        logger.info(f"Session created: {event.session}")

    def on_session_updated(self, event: SessionUpdated):
        logger.info(f"Session updated: {event.session}")

    def on_input_audio_buffer_speech_started(self, event: InputAudioBufferSpeechStarted):
        logger.info(f"TODO: CHECK : Server VAD: User speech started at {event.audio_start_ms}ms for item ID {event.item_id}")
        # if self._client.options.turn_detection is not None:
        #     self._client.clear_input_audio_buffer()
        #     self._client.cancel_response()
        #     self._audio_player.drain_and_restart()

    def on_response_output_item_added(self, event: ResponseOutputItemAdded):
        logger.debug(f"Output item added for response ID {event.response_id} with item: {event.item}")
        if event.item.get("type") == "function_call":
            call_id = event.item.get("call_id")
            function_name = event.item.get("name")
            if call_id and function_name:
                with self._lock:
                    # Only register the call_id if we haven't seen it before
                    if call_id in self._call_id_to_function_name:
                        logger.debug(f"Ignoring duplicated function call registration for call_id: {call_id}")
                    else:
                        self._call_id_to_function_name[call_id] = function_name
                        logger.debug(f"Registered new function call. Call ID: {call_id}, Function Name: {function_name}")
            else:
                logger.warning("Function call item missing 'call_id' or 'name' fields.")

    def on_response_function_call_arguments_delta(self, event: ResponseFunctionCallArgumentsDelta):
        logger.debug(f"Function call arguments delta for call ID {event.call_id}: {event.delta}")

    def on_response_function_call_arguments_done(self, event: ResponseFunctionCallArgumentsDone):
        call_id = event.call_id
        arguments_str = event.arguments

        with self._lock:
            function_name = self._call_id_to_function_name.pop(call_id, None)

        if not function_name:
            logger.error(f"No function name found for call ID: {call_id}")
            return

        try:
            self._function_processing = True
            logger.info(f"Executing function '{function_name}' with arguments: {arguments_str} for call ID {call_id}")
            function_output = self._functions.execute(function_name, arguments_str)
            logger.info(f"Function output for call ID {call_id}: {function_output}")
            self._client.generate_response_from_function_call(call_id, function_output)
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse arguments for call ID {call_id}: {e}")
            return
        finally:
            self._function_processing = False

    def on_unhandled_event(self, event_type: str, event_data: Dict[str, Any]):
        logger.warning(f"Unhandled Event: {event_type} - {event_data}")

    def handle_audio_delta(self, event: ResponseAudioDelta):
        delta_audio = event.delta
        if delta_audio:
            try:
                audio_bytes = base64.b64decode(delta_audio)
                
                # Auto-detect and update sample rate from first chunk if needed
                if len(audio_bytes) > 0:
                    detected_rate = self._audio_player.auto_detect_sample_rate(audio_bytes)
                    if detected_rate != self._audio_player.sample_rate:
                        logging.info(f"Detected sample rate: {detected_rate}Hz, updating audio player sample rate.")
                        self._audio_player.update_sample_rate(detected_rate)
                
                self._audio_player.enqueue_audio_data(audio_bytes)
                logger.debug(f"Enqueued {len(audio_bytes)} bytes of audio data")
            except base64.binascii.Error as e:
                logger.error(f"Failed to decode audio delta: {e}")
        else:
            logger.warning("Received 'ResponseAudioDelta' event without 'delta' field.")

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

        azure_openai_endpoint, api_key, azure_api_version = get_openai_configuration()
        # if not api_key:
        #     return
        
        logger.debug(f"Configuration loaded - endpoint: {azure_openai_endpoint is not None}, api_key: {api_key is not None}")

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
        event_handler = MyRealtimeEventHandler(audio_player=audio_player, functions=None)

        instructions = "You are a helpful assistant. Respond concisely. If user asks to tell story, tell story very shortly."
        # instructions = "You are PLUSHIE, a friendly, encouraging plush toy who loves to play counting games with children. \
        # Your goal is to engage the child in playful counting activities appropriate to their age (between 3 and 5 years). \
        # Always be positive and supportive. Use simple, clear language. Give encouragement and celebrate success. \
        # If the child struggles, gently help them and model the counting."

        # Define RealtimeOptions
        options = RealtimeAIOptions(
            api_key=api_key,
            model="gpt-4o-mini-realtime-preview-2024-12-17",
            modalities=["audio", "text"],
            instructions=instructions,
            turn_detection=None,
            tools=None,
            tool_choice="auto",
            temperature=0.8,
            voice="ballad",
        )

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
        )
        logger.debug("AudioCapture initialized")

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
