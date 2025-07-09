import json
import logging
import uuid
import threading
import queue
from typing import Optional, Type

try:
    from src.options.realtime_ai_options import RealtimeAIOptions
    from src.client.web_socket_manager import WebSocketManager
    from src.common.realtime_ai_events import (
        EventBase,
        ErrorEvent,
        ErrorDetails,
        InputAudioBufferSpeechStopped,
        InputAudioBufferCommitted,
        ConversationItemCreated,
        ConversationItemInputAudioTranscriptionCompleted,
        ResponseCreated,
        ResponseContentPartAdded,
        ResponseAudioTranscriptDelta,
        RateLimit,
        RateLimitsUpdated,
        ResponseAudioDelta,
        ResponseAudioDone,
        ResponseAudioTranscriptDone,
        ResponseContentPartDone,
        ResponseOutputItemDone,
        ResponseDone,
        SessionCreated,
        SessionUpdated,
        InputAudioBufferSpeechStarted,
        ResponseOutputItemAdded,
        ResponseFunctionCallArgumentsDelta,
        ResponseFunctionCallArgumentsDone,
        InputAudioBufferCleared,
        ReconnectedEvent
    )
    from src.common.colored_logging import get_colored_logger
except ImportError:
    # Fallback for relative imports when run as script
    from ..options.realtime_ai_options import RealtimeAIOptions
    from .web_socket_manager import WebSocketManager
    from ..common.realtime_ai_events import (
        EventBase,
        ErrorEvent,
        ErrorDetails,
        InputAudioBufferSpeechStopped,
        InputAudioBufferCommitted,
        ConversationItemCreated,
        ConversationItemInputAudioTranscriptionCompleted,
        ResponseCreated,
        ResponseContentPartAdded,
        ResponseAudioTranscriptDelta,
        RateLimit,
        RateLimitsUpdated,
        ResponseAudioDelta,
        ResponseAudioDone,
        ResponseAudioTranscriptDone,
        ResponseContentPartDone,
        ResponseOutputItemDone,
        ResponseDone,
        SessionCreated,
        SessionUpdated,
        InputAudioBufferSpeechStarted,
        ResponseOutputItemAdded,
        ResponseFunctionCallArgumentsDelta,
        ResponseFunctionCallArgumentsDone,
        InputAudioBufferCleared,
        ReconnectedEvent
    )
    try:
        from ..common.colored_logging import get_colored_logger
    except ImportError:
        import logging
        def get_colored_logger(name, level=None):
            return logging.getLogger(name)

logger = get_colored_logger(__name__)


class RealtimeAIServiceManager:
    """
    Manages WebSocket connection and communication with OpenAI's Realtime API synchronously.
    """

    def __init__(self, options: RealtimeAIOptions):
        self._options = options
        self._websocket_manager = WebSocketManager(options, self)
        self._event_queue = queue.Queue()
        self._is_connected = False
        self._thread_running_event = threading.Event()

    def connect(self):
        try:
            self._websocket_manager.connect()
            self._is_connected = True
            logger.info("RealtimeAIServiceManager: Connection started to WebSocket.")
        except Exception as e:
            logger.error(f"RealtimeAIServiceManager: Unexpected error during connect: {e}")

    def disconnect(self):
        try:
            self._event_queue.put(None)  # Signal the event loop to stop
            self._websocket_manager.disconnect()
            self._is_connected = False
            logger.warning("RealtimeAIServiceManager: WebSocket disconnection started.")
        except Exception as e:
            logger.error(f"RealtimeAIServiceManager: Unexpected error during disconnect: {e}")

    def send_event(self, event: dict):
        try:
            self._websocket_manager.send(event)
            logger.debug(f"RealtimeAIServiceManager: Sent event: {event.get('type')}")
        except Exception as e:
            logger.error(f"RealtimeAIServiceManager: Failed to send event {event.get('type')}: {e}")

    def on_connected(self, reconnection: bool = False):
        logger.info("RealtimeAIServiceManager: WebSocket connected.")
        self.update_session(self._options)
        if reconnection:
            # If it's a reconnection, trigger a ReconnectedEvent
            reconnect_event = ReconnectedEvent(
                event_id=self._generate_event_id(), 
                type="reconnect",
            )
            self.on_message_received(json.dumps(reconnect_event.__dict__))  # Sending ReconnectedEvent as JSON string
            logger.debug("RealtimeAIServiceManager: ReconnectedEvent sent.")
        logger.debug("RealtimeAIServiceManager: session.update event sent.")

    def on_disconnected(self, status_code: int, reason: str):
        logger.warning(f"RealtimeAIServiceManager: WebSocket disconnected: {status_code} - {reason}")

    def on_error(self, error: Exception):
        logger.error(f"RealtimeAIServiceManager: WebSocket error: {error}")

    def on_message_received(self, message: str):
        try:
            json_object = json.loads(message)
            event = self.parse_realtime_event(json_object)
            if event:
                self._event_queue.put_nowait(event)
                logger.debug(f"RealtimeAIServiceManager: Event queued: {event.type}")
        except json.JSONDecodeError as e:
            logger.error(f"RealtimeAIServiceManager: JSON parse error: {e}")

    def parse_realtime_event(self, json_object: dict) -> Optional[EventBase]:

        event_type = json_object.get("type")
        event_class = self._get_event_class(event_type)
        if event_class:
            try:
                if event_type == "error" and 'error' in json_object:
                    # Convert error dict to ErrorDetails dataclass
                    error_data = json_object['error']
                    error_details = ErrorDetails(**error_data)
                    return ErrorEvent(event_id=json_object['event_id'], type=event_type, error=error_details)
                elif event_type == "rate_limits.updated" and 'rate_limits' in json_object:
                    rate_limits_data = json_object['rate_limits']
                    rate_limits = [RateLimit(**rate) for rate in rate_limits_data]
                    return RateLimitsUpdated(event_id=json_object['event_id'], type=event_type, rate_limits=rate_limits)
                elif event_type == "response.content_part.done":
                    # Ensure only relevant fields are passed
                    return ResponseContentPartDone(
                        event_id=json_object['event_id'], 
                        type=event_type,
                        response_id=json_object.get('response_id'),
                        item_id=json_object.get('item_id'),
                        output_index=json_object.get('output_index'),
                        content_index=json_object.get('content_index'),
                        part=json_object.get('part')
                    )
                elif event_type == "response.content_part.added":
                    # Ensure only relevant fields are passed
                    return ResponseContentPartAdded(
                        event_id=json_object['event_id'], 
                        type=event_type,
                        response_id=json_object.get('response_id'),
                        item_id=json_object.get('item_id'),
                        output_index=json_object.get('output_index'),
                        content_index=json_object.get('content_index'),
                        part=json_object.get('part')
                    )
                elif event_type == "response.function_call_arguments.done":
                    # Ensure only relevant fields are passed
                    return ResponseFunctionCallArgumentsDone(
                        event_id=json_object['event_id'], 
                        type=event_type,
                        response_id=json_object.get('response_id'),
                        item_id=json_object.get('item_id'),
                        output_index=json_object.get('output_index'),
                        call_id=json_object.get('call_id'),
                        arguments=json_object.get('arguments')
                    )
                elif event_type in ["response.audio.transcript.delta", "response.audio_transcript.delta"]:
                    # Handle audio transcript delta events
                    return ResponseAudioTranscriptDelta(
                        event_id=json_object['event_id'],
                        type=event_type,
                        response_id=json_object.get('response_id'),
                        item_id=json_object.get('item_id'),
                        output_index=json_object.get('output_index'),
                        content_index=json_object.get('content_index'),
                        delta=json_object.get('delta', '')
                    )
                elif event_type in ["response.audio.transcript.done", "response.audio_transcript.done"]:
                    # Handle audio transcript done events
                    return ResponseAudioTranscriptDone(
                        event_id=json_object['event_id'],
                        type=event_type,
                        response_id=json_object.get('response_id'),
                        item_id=json_object.get('item_id'),
                        output_index=json_object.get('output_index'),
                        content_index=json_object.get('content_index'),
                        transcript=json_object.get('transcript', '')
                    )
                else:
                    return event_class(**json_object)
            except TypeError as e:
                logger.error(f"Error creating event object for {event_type}: {e}")
        else:
            logger.warning(f"RealtimeAIServiceManager: Unknown message type received: {event_type}")
        return None

    def update_session(self, options: RealtimeAIOptions) -> dict:
        event = {
            "event_id": self._generate_event_id(),
            "type": "session.update",
            "session": {
                "modalities": options.modalities,
                "instructions": options.instructions,
                "voice": options.voice,
                "input_audio_format": options.input_audio_format,
                "output_audio_format": options.output_audio_format,
                "input_audio_transcription": {
                    "model": options.input_audio_transcription_model
                },
                "turn_detection": options.turn_detection,
                "tools": options.tools,
                "tool_choice": options.tool_choice,
                "temperature": options.temperature,
                "max_response_output_tokens": options.max_output_tokens,

                "language": options.language,
                "asr_model": options.asr_model,
                "speed": options.speed,
                
                # CLIENT IDENTITY FIELDS
                "client_id": options.client_id,
                "device_name": options.device_name,
                "user_id": options.user_id,
                "device_type": options.device_type,
                "client_version": options.client_version,
                "location": options.location,
                "timezone": options.timezone,
                "device_capabilities": options.device_capabilities
            }
        }
        self.send_event(event)

    def clear_event_queue(self):
        """Clears all events in the event queue."""
        try:
            self._event_queue.queue.clear()
            logger.info("RealtimeAIServiceManager: Event queue cleared.")
        except Exception as e:
            logger.error(f"RealtimeAIServiceManager: Failed to clear event queue: {e}")

    def _get_event_class(self, event_type: str) -> Optional[Type[EventBase]]:
        event_mapping = {
            "error": ErrorEvent,
            "input_audio_buffer.speech_stopped": InputAudioBufferSpeechStopped,
            "input_audio_buffer.committed": InputAudioBufferCommitted,
            "conversation.item.created": ConversationItemCreated,
            "response.created": ResponseCreated,
            "response.content_part.added": ResponseContentPartAdded,
            "response.audio.delta": ResponseAudioDelta,
            "response.audio.transcript.delta": ResponseAudioTranscriptDelta,  # Fixed: dot instead of underscore
            "response.audio_transcript.delta": ResponseAudioTranscriptDelta,   # Keep both for compatibility
            "conversation.item.input_audio_transcription.completed": ConversationItemInputAudioTranscriptionCompleted,
            "rate_limits.updated": RateLimitsUpdated,
            "response.audio.done": ResponseAudioDone,
            "response.audio.transcript.done": ResponseAudioTranscriptDone,    # Fixed: dot instead of underscore
            "response.audio_transcript.done": ResponseAudioTranscriptDone,     # Keep both for compatibility
            "response.content_part.done": ResponseContentPartDone,
            "response.output_item.done": ResponseOutputItemDone,
            "response.done": ResponseDone,
            "session.created": SessionCreated,
            "session.updated": SessionUpdated,
            "input_audio_buffer.speech_started": InputAudioBufferSpeechStarted,
            "response.output_item.added": ResponseOutputItemAdded,
            "response.function_call_arguments.delta": ResponseFunctionCallArgumentsDelta,
            "response.function_call_arguments.done": ResponseFunctionCallArgumentsDone,
            "input_audio_buffer.cleared": InputAudioBufferCleared,
            "reconnected": ReconnectedEvent
        }
        return event_mapping.get(event_type)

    def get_next_event(self, timeout=2.0) -> Optional[EventBase]:  # Reduced timeout from 5.0 to 2.0
        try:
            logger.debug("RealtimeAIServiceManager: Waiting for next event...")
            return self._event_queue.get(timeout=timeout)
        except queue.Empty:
            raise

    def _generate_event_id(self) -> str:
        return f"event_{uuid.uuid4()}"
    
    @property
    def options(self):
        return self._options

    @options.setter
    def options(self, options: RealtimeAIOptions):
        self._options = options
        if self._websocket_manager:
            self._websocket_manager.options = options
        logger.info("RealtimeAIServiceManager: Options updated.")
