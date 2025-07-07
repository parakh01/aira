import logging
import base64
import os, json
from typing import Any, Dict
import threading
from pathlib import Path
from enum import Enum, auto

from src.client.audio_playback import AudioPlayer
from src.client.audio_capture import AudioCapture, AudioCaptureEventHandler
from src.common.realtime_ai_events import *
from src.client.realtime_ai_event_handler import RealtimeAIEventHandler
from src.client.realtime_ai_client import RealtimeAIClient
from src.options.audio_stream_options import AudioStreamOptions
from src.options.realtime_ai_options import RealtimeAIOptions



logging_level = logging.DEBUG  # Set the logging level to DEBUG for detailed output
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

# Root logger for general logging
logger = logging.getLogger()

SCRIPT_DIR = Path(__file__).resolve().parent
RESOURCES_DIR = SCRIPT_DIR / "resources"

class ConversationState(Enum):
    IDLE = auto()
    KEYWORD_DETECTED = auto()
    CONVERSATION_ACTIVE = auto()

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
        self._state = ConversationState.IDLE
        self._silence_timeout = 10  # Silence timeout in seconds for rearming keyword detection
        self._silence_timer = None
        
        # DEBUG: Add initialization logging
        logger.debug(f"MyAudioCaptureEventHandler initialized with state: {self._state}")
        logger.debug(f"Client type: {type(client)}")
        logger.debug(f"Event handler type: {type(event_handler)}")

    def send_audio_data(self, audio_data: bytes):
        """
        Sends audio data to the RealtimeClient.

        :param audio_data: Raw audio data in bytes.
        """
        # logger.debug(f"send_audio_data called - State: {self._state}, Audio data length: {len(audio_data) if audio_data else 0}")
        
        if self._state == ConversationState.CONVERSATION_ACTIVE:
            logger.info("Sending audio data to the client.")
            self._client.send_audio(audio_data)
        else:
            logger.debug(f"Not sending audio data - state is {self._state}, expected {ConversationState.CONVERSATION_ACTIVE}")

    def on_speech_start(self):
        """
        Handles actions to perform when speech starts.
        """
        logger.info("Local VAD: User speech started")
        logger.info(f"on_speech_start: Current state: {self._state}")
        
        # DEBUG: Add more detailed logging
        logger.debug(f"Speech start - checking conditions:")
        logger.debug(f"  - Current state: {self._state}")
        logger.debug(f"  - KEYWORD_DETECTED: {ConversationState.KEYWORD_DETECTED}")
        logger.debug(f"  - CONVERSATION_ACTIVE: {ConversationState.CONVERSATION_ACTIVE}")
        logger.debug(f"  - Audio playing: {self._event_handler.is_audio_playing()}")

        if self._state == ConversationState.KEYWORD_DETECTED or self._state == ConversationState.CONVERSATION_ACTIVE:
            logger.debug("Transitioning to CONVERSATION_ACTIVE state")
            self._set_state(ConversationState.CONVERSATION_ACTIVE)
            self._cancel_silence_timer()
        else:
            logger.debug(f"No state transition - current state {self._state} doesn't match expected states")

        if (self._event_handler.is_audio_playing() and
            self._state == ConversationState.CONVERSATION_ACTIVE):
            logger.info("User started speaking while assistant is responding; interrupting the assistant's response.")
            self._client.clear_input_audio_buffer()
            self._client.cancel_response()
            self._event_handler.audio_player.drain_and_restart()

    def on_speech_end(self):
        """
        Handles actions to perform when speech ends.
        """
        logger.info("Local VAD: User speech ended")
        logger.info(f"on_speech_end: Current state: {self._state}")
        
        # DEBUG: Add more detailed logging
        logger.debug(f"Speech end - checking conditions:")
        logger.debug(f"  - Current state: {self._state}")
        logger.debug(f"  - Turn detection: {self._client.options.turn_detection if hasattr(self._client, 'options') else 'N/A'}")

        if self._state == ConversationState.CONVERSATION_ACTIVE and self._client.options.turn_detection is None:
            logger.debug("Using local VAD; requesting the client to generate a response after speech ends.")
            self._client.generate_response()
            logger.debug("Conversation is active. Starting silence timer.")
            self._start_silence_timer()
        else:
            logging.debug("No response generation needed - either not in CONVERSATION_ACTIVE state or turn detection is enabled.")
            # logger.debug(f"No response generation - state: {self._state}, turn_detection: {getattr(self._client, 'options', {}).get('turn_detection', 'N/A')}")

    def on_keyword_detected(self, result):
        """
        Called when a keyword is detected.

        :param result: The recognition result containing details about the detected keyword.
        """
        logger.info(f"Local Keyword: User keyword detected: {result}")
        logger.debug(f"Keyword detection - previous state: {self._state}")
        
        # DEBUG: Check if client has send_text method
        if hasattr(self._client, 'send_text'):
            logger.debug("Client has send_text method, calling it")
            self._client.send_text("Hello")
        else:
            logger.error("Client does not have send_text method!")
            logger.debug(f"Available client methods: {[method for method in dir(self._client) if not method.startswith('_')]}")
        
        self._set_state(ConversationState.KEYWORD_DETECTED)
        self._start_silence_timer()
        logger.debug(f"Keyword detection complete - new state: {self._state}")

    def _start_silence_timer(self):
        logger.debug(f"Starting silence timer - timeout: {self._silence_timeout}s")
        self._cancel_silence_timer()
        self._silence_timer = threading.Timer(self._silence_timeout, self._reset_state_due_to_silence)
        self._silence_timer.start()
        logger.debug("Silence timer started successfully")

    def _cancel_silence_timer(self):
        if self._silence_timer:
            logger.debug("Cancelling existing silence timer")
            self._silence_timer.cancel()
            self._silence_timer = None
        else:
            logger.debug("No silence timer to cancel")

    def _reset_state_due_to_silence(self):
        logger.debug(f"Silence timeout triggered - checking conditions:")
        logger.debug(f"  - Audio playing: {self._event_handler.is_audio_playing()}")
        logger.debug(f"  - Function processing: {self._event_handler.is_function_processing()}")
        
        if self._event_handler.is_audio_playing() or self._event_handler.is_function_processing():
            logger.info("Assistant is responding or processing a function. Waiting to reset keyword detection.")
            self._start_silence_timer()
            return

        logger.info("Silence timeout reached. Rearming keyword detection.")
        logger.debug("Clearing input audio buffer.")
        
        if hasattr(self._client, 'clear_input_audio_buffer'):
            self._client.clear_input_audio_buffer()
        else:
            logger.debug("Client does not have clear_input_audio_buffer method")
            
        self._set_state(ConversationState.IDLE)

    def _set_state(self, new_state: ConversationState):
        logger.debug(f"State transition: {self._state} -> {new_state}")
        old_state = self._state
        self._state = new_state
        
        if new_state != ConversationState.CONVERSATION_ACTIVE:
            logger.debug("New state is not CONVERSATION_ACTIVE, cancelling silence timer")
            self._cancel_silence_timer()
        
        logger.info(f"State changed from {old_state} to {new_state}")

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

    def on_input_audio_buffer_cleared(self, event: InputAudioBufferCleared):
        logger.info("Input audio buffer cleared.")

    def on_reconnected(self, event: ReconnectedEvent):
        logger.info("Reconnected...")

    def on_input_audio_buffer_committed(self, event: InputAudioBufferCommitted):
        logger.debug(f"Audio Buffer Committed: {event.item_id}")

    def on_conversation_item_created(self, event: ConversationItemCreated):
        logger.debug(f"New Conversation Item: {event.item}")

    def on_response_created(self, event: ResponseCreated):
        logger.debug(f"Response Created: {event.response}")

    def on_response_content_part_added(self, event: ResponseContentPartAdded):
        logger.debug(f"New Part Added: {event.part}")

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
        logger.info(f"User transcription complete: {event.transcript}")

    def on_response_audio_done(self, event: ResponseAudioDone):
        logger.debug(f"Audio done for response ID {event.response_id}, item ID {event.item_id}")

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
                self._audio_player.enqueue_audio_data(audio_bytes)
            except base64.binascii.Error as e:
                logger.error(f"Failed to decode audio delta: {e}")
        else:
            logger.warning("Received 'ResponseAudioDelta' event without 'delta' field.")

def get_openai_configuration():
    # The Azure endpoint shall be in the format: "wss://<service-name>.openai.azure.com/openai/realtime"
    azure_endpoint = os.getenv("AZURE_OPENAI_ENDPOINT")
    api_key = None
    azure_api_version = None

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
        if not api_key:
            return
        
        logger.debug(f"Configuration loaded - endpoint: {azure_openai_endpoint is not None}, api_key: {api_key is not None}")

        # Initialize AudioPlayer
        logger.debug("Initializing AudioPlayer")
        audio_player = AudioPlayer(enable_wave_capture=False)
        logger.debug("AudioPlayer initialized")

        # Initialize RealtimeAIClient with MyRealtimeEventHandler to handle events
        logger.debug("Initializing event handler")
        event_handler = MyRealtimeEventHandler(audio_player=audio_player, functions=None)

        options = RealtimeAIOptions(
            api_key=api_key,
            model="gpt-4o-realtime-preview",
            modalities=["audio", "text"],
            instructions="You are a helpful assistant. Respond concisely. You have access to a variety of tools to analyze, translate and review text and code.",
            turn_detection=False,
            tools=None,
            tool_choice="auto",
            temperature=0.8,
            voice="echo",
            enable_auto_reconnect=True,
            azure_openai_endpoint=azure_openai_endpoint,
            azure_openai_api_version=azure_api_version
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
                "threshold": 0.25,
                "min_speech_duration": 0.3,
                "min_silence_duration": 1.0,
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
                "min_silence_duration": 1.0
            }

        logger.debug(f"VAD parameters: {vad_parameters}")

        # Check if keyword model file exists
        keyword_model_path = str(RESOURCES_DIR / "kws.table")
        logger.debug(f"Keyword model path: {keyword_model_path}")
        logger.debug(f"Keyword model exists: {os.path.exists(keyword_model_path)}")

        # Initialize AudioCapture with the event handler
        logger.debug("Initializing AudioCapture")
        audio_capture = AudioCapture(
            event_handler=audio_capture_event_handler,
            sample_rate=24000,
            channels=1,
            frames_per_buffer=1024,
            buffer_duration_sec=1.5,  # Increased from 1.0 to capture more pre-speech audio
            cross_fade_duration_ms=20,
            vad_parameters=vad_parameters,
            enable_wave_capture=False,
            keyword_model_file=keyword_model_path,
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
