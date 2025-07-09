import logging
from .realtime_ai_client import RealtimeAIClient
from .audio_capture import AudioCaptureEventHandler

# Import colored logging
try:
    from ..common.colored_logging import get_colored_logger
except ImportError:
    try:
        from src.common.colored_logging import get_colored_logger
    except ImportError:
        def get_colored_logger(name, level=None):
            return logging.getLogger(name)

logger = get_colored_logger(__name__)


class MyAudioCaptureEventHandler(AudioCaptureEventHandler):
    def __init__(self, client: RealtimeAIClient, event_handler):
        """
        Initializes the event handler.
        
        :param client: Instance of RealtimeClient.
        :param event_handler: Instance of MyRealtimeEventHandler.
        """
        self._client = client
        self._event_handler = event_handler
        
        # Store reference to audio capture for echo cancellation
        self._audio_capture = None
        
        # DEBUG: Add initialization logging
        # logger.debug(f"MyAudioCaptureEventHandler initialized with state: {self._state}")
        logger.debug(f"Client type: {type(client)}")
        logger.debug(f"Event handler type: {type(event_handler)}")

    def set_audio_capture(self, audio_capture):
        """Set reference to audio capture for echo cancellation notifications."""
        self._audio_capture = audio_capture
        
    def notify_output_playing(self, is_playing: bool):
        """Notify audio capture about output playback state for echo cancellation."""
        if self._audio_capture and hasattr(self._audio_capture, 'echo_canceller') and self._audio_capture.echo_canceller:
            self._audio_capture.echo_canceller.set_output_playing(is_playing)
            logger.debug(f"Notified echo canceller: output playing = {is_playing}")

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

