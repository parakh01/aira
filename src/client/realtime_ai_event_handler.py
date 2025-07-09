from abc import ABC, abstractmethod
from typing import Any, Dict
try:
    from src.common.realtime_ai_events import *
    from src.common.colored_logging import get_colored_logger
except ImportError:
    # Fallback for relative imports when run as script
    from ..common.realtime_ai_events import *
    try:
        from ..common.colored_logging import get_colored_logger
    except ImportError:
        import logging
        def get_colored_logger(name, level=None):
            return logging.getLogger(name)
import threading
from .audio_playback import AudioPlayer
import base64
import json
import logging  
from .realtime_ai_client import RealtimeAIClient

logger = get_colored_logger(__name__)

class RealtimeAIEventHandler(ABC):
    """Interface for handling real-time events."""

    @abstractmethod
    def on_error(self, event: ErrorEvent) -> None:
        pass

    @abstractmethod
    def on_input_audio_buffer_speech_stopped(self, event: InputAudioBufferSpeechStopped) -> None:
        pass

    @abstractmethod
    def on_input_audio_buffer_committed(self, event: InputAudioBufferCommitted) -> None:
        pass

    @abstractmethod
    def on_conversation_item_created(self, event: ConversationItemCreated) -> None:
        pass

    @abstractmethod
    def on_response_created(self, event: ResponseCreated) -> None:
        pass

    @abstractmethod
    def on_response_content_part_added(self, event: ResponseContentPartAdded) -> None:
        pass

    @abstractmethod
    def on_response_audio_delta(self, event: ResponseAudioDelta) -> None:
        pass

    @abstractmethod
    def on_response_audio_transcript_delta(self, event: ResponseAudioTranscriptDelta) -> None:
        pass

    @abstractmethod
    def on_rate_limits_updated(self, event: RateLimitsUpdated) -> None:
        pass

    @abstractmethod
    def on_conversation_item_input_audio_transcription_completed(self, event: ConversationItemInputAudioTranscriptionCompleted) -> None:
        pass

    @abstractmethod
    def on_response_audio_done(self, event: ResponseAudioDone) -> None:
        pass

    @abstractmethod
    def on_response_audio_transcript_done(self, event: ResponseAudioTranscriptDone) -> None:
        pass

    @abstractmethod
    def on_response_content_part_done(self, event: ResponseContentPartDone) -> None:
        pass

    @abstractmethod
    def on_response_output_item_done(self, event: ResponseOutputItemDone) -> None:
        pass

    @abstractmethod
    def on_response_done(self, event: ResponseDone) -> None:
        pass

    @abstractmethod
    def on_session_created(self, event: SessionCreated) -> None:
        pass

    @abstractmethod
    def on_session_updated(self, event: SessionUpdated) -> None:
        pass

    @abstractmethod
    def on_input_audio_buffer_speech_started(self, event: InputAudioBufferSpeechStarted) -> None:
        pass

    @abstractmethod
    def on_response_output_item_added(self, event: ResponseOutputItemAdded) -> None:
        pass

    @abstractmethod
    def on_response_function_call_arguments_delta(self, event: ResponseFunctionCallArgumentsDelta) -> None:
        pass

    @abstractmethod
    def on_response_function_call_arguments_done(self, event: ResponseFunctionCallArgumentsDone) -> None:
        pass

    @abstractmethod
    def on_unhandled_event(self, event_type: str, event_data: Dict[str, Any]) -> None:
        import logging
        logging.warning(f"Unhandled Event Type: {event_type}, Data: {event_data}")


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
        
        # Audio collection for complete playback (instead of streaming)
        self._collected_audio_data = []
        self._collecting_audio = False
        self._current_response_id = None
        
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
        
        # Start collecting audio for this response
        with self._lock:
            self._current_response_id = event.response.get('id')
            self._collected_audio_data = []
            self._collecting_audio = False
            logger.info(f"🎵 Started new response collection for ID: {self._current_response_id}")

    def on_response_content_part_added(self, event: ResponseContentPartAdded):
        logger.debug(f"New Part Added: {event.part}")
        # If this is an audio part, start collecting audio data
        if event.part and event.part.get("type") == "audio":
            logger.info("🎵 Audio content part added - preparing to collect audio stream")
            self._audio_player.clear_buffer_completely()
            with self._lock:
                self._collecting_audio = True
                self._collected_audio_data = []
                logger.info("📦 Started collecting audio deltas for complete playback")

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
        logger.info("🎵 Response audio stream completed - now playing complete audio")
        
        # Play all collected audio at once for smoother playback
        with self._lock:
            if self._collecting_audio and self._collected_audio_data:
                logger.info(f"🎶 Playing complete audio response: {len(self._collected_audio_data)} chunks collected")
                
                # Concatenate all audio chunks into one complete audio stream
                complete_audio = b''.join(self._collected_audio_data)
                logger.info(f"🎵 Complete audio size: {len(complete_audio)} bytes")
                
                # Enqueue the complete audio for smooth playback
                if complete_audio:
                    # Check if AudioPlayer is running
                    if not self._audio_player.is_running:
                        logger.warning("⚠️ AudioPlayer is not running! Starting it now...")
                        self._audio_player.start()
                    
                    # Temporarily set min_buffer_fill to 1 for immediate playback of complete audio
                    original_min_buffer_fill = self._audio_player.min_buffer_fill
                    self._audio_player.min_buffer_fill = 1
                    logger.info(f"🔧 Temporarily set min_buffer_fill from {original_min_buffer_fill} to 1")
                    
                    self._audio_player.enqueue_audio_data(complete_audio)
                    logger.info(f"✅ Complete audio enqueued for playback (queue size: {self._audio_player.buffer.qsize()})")
                    
                    # Reset min_buffer_fill after a short delay (let playback start)
                    import threading
                    def reset_buffer_fill():
                        import time
                        time.sleep(0.1)  # Small delay to let playback start
                        self._audio_player.min_buffer_fill = original_min_buffer_fill
                        logger.debug(f"🔧 Reset min_buffer_fill to {original_min_buffer_fill}")
                    
                    reset_thread = threading.Thread(target=reset_buffer_fill, daemon=True)
                    reset_thread.start()
                else:
                    logger.warning("⚠️ No audio data collected to play")
                
                # Reset collection state
                self._collecting_audio = False
                self._collected_audio_data = []
            else:
                logger.info("ℹ️ No audio collection in progress or no data collected")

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
                
                # Only auto-detect sample rate from larger chunks to avoid false detections
                if len(audio_bytes) > 0 and not hasattr(self, '_sample_rate_detected'):
                    # Only attempt detection on chunks that are substantial enough
                    if len(audio_bytes) >= 1024:  # At least 1KB for reliable detection
                        detected_rate = self._audio_player.auto_detect_sample_rate(audio_bytes)
                        detected_rate = 24000  # Forcing to 24kHz for now # FIXME
                        if detected_rate != self._audio_player.sample_rate:
                            logger.info(f"Detected sample rate: {detected_rate}Hz, updating audio player sample rate.")
                            self._audio_player.update_sample_rate(detected_rate)
                        self._sample_rate_detected = True
                    else:
                        logger.debug(f"Chunk too small for rate detection ({len(audio_bytes)} bytes), using default")
                
                # Check if we're collecting audio for complete playback
                with self._lock:
                    if self._collecting_audio:
                        # Collect audio chunk instead of immediately playing
                        self._collected_audio_data.append(audio_bytes)
                        logger.debug(f"📦 Collected audio chunk: {len(audio_bytes)} bytes (total chunks: {len(self._collected_audio_data)})")
                    else:
                        # Fallback to immediate playback if not collecting
                        self._audio_player.enqueue_audio_data(audio_bytes)
                        logger.debug(f"Enqueued {len(audio_bytes)} bytes of audio data (queue size: {self._audio_player.buffer.qsize()})")
                
            except base64.binascii.Error as e:
                logger.error(f"Failed to decode audio delta: {e}")
            except Exception as e:
                logger.error(f"Error processing audio delta: {e}")
        else:
            logger.warning("Received 'ResponseAudioDelta' event without 'delta' field.")
