import logging
import pyaudio
import numpy as np
import queue
import threading
import time
import wave
from typing import Optional

# Constants for PyAudio Configuration
FORMAT = pyaudio.paInt16
CHANNELS = 2  # Stereo for USB audio devices
RATE = 24000  # Default sample rate (will be auto-detected from audio)
FRAMES_PER_BUFFER = 1024

try:
    from ..common.colored_logging import get_colored_logger
except ImportError:
    try:
        from src.common.colored_logging import get_colored_logger
    except ImportError:
        import logging
        def get_colored_logger(name, level=None):
            return logging.getLogger(name)

logger = get_colored_logger(__name__)


class AudioPlayer:
    """Handles audio playback for decoded audio data using PyAudio."""

    def __init__(
        self,
        min_buffer_fill=3,
        max_buffer_size=0,
        enable_wave_capture=False,
        output_filename: Optional[str] = None,
        output_device_index: Optional[int] = None,
        sample_rate: int = RATE
    ):
        """
        Initializes the AudioPlayer with a pre-fetch buffer threshold.

        :param min_buffer_fill: Minimum number of buffers that should be filled before starting playback.
        :param max_buffer_size: Maximum size of the buffer queue. 0 means unlimited.
        :param enable_wave_capture: Flag to enable capturing played audio to wave files.
        :param output_filename: Filename for the wave capture, defaults to 'playback_output.wav'.
        :param output_device_index: Specific output device index to use. None for default.
        :param sample_rate: Sample rate for audio playback. Auto-detected if 0.
        """
        self.initial_min_buffer_fill = min_buffer_fill
        self.min_buffer_fill = min_buffer_fill
        self.buffer = queue.Queue(maxsize=max_buffer_size)
        self.pyaudio_instance = pyaudio.PyAudio()
        self.stream = None
        self.stop_event = threading.Event()
        self.playback_complete_event = threading.Event()
        self.buffer_lock = threading.Lock()
        self.enable_wave_capture = enable_wave_capture
        self.output_filename = output_filename or "playback_output.wav"
        self.wave_file = None
        self.buffers_played = 0
        self.is_running = False
        self.thread = None
        self.output_device_index = output_device_index
        self.sample_rate = sample_rate if sample_rate > 0 else RATE

        # Lock for thread-safe operations
        self.lock = threading.RLock()

        # Track actual playback state for interruption support
        self._currently_playing = False
        self._playback_lock = threading.Lock()

        # Echo cancellation callback
        self.echo_cancellation_callback = None

        # Initialize wave file if capture is enabled
        if self.enable_wave_capture:
            self._initialize_wave_file()

    def set_echo_cancellation_callback(self, callback):
        """Set callback to notify about playback state for echo cancellation."""
        self.echo_cancellation_callback = callback
        logger.debug("Echo cancellation callback set")

    def _notify_playback_state(self, is_playing: bool):
        """Notify echo cancellation about playback state."""
        if self.echo_cancellation_callback:
            try:
                self.echo_cancellation_callback(is_playing)
            except Exception as e:
                logger.error(f"Error in echo cancellation callback: {e}")

    def _initialize_wave_file(self):
        """Sets up the wave file for capturing playback if enabled."""
        if self.enable_wave_capture:
            try:
                self.wave_file = wave.open(self.output_filename, "wb")
                self.wave_file.setnchannels(CHANNELS)
                self.wave_file.setsampwidth(self.pyaudio_instance.get_sample_size(FORMAT))
                self.wave_file.setframerate(self.sample_rate)
                logger.info(f"Wave file '{self.output_filename}' initialized for capture at {self.sample_rate}Hz.")
            except Exception as e:
                logger.error(f"Error opening wave file for playback capture: {e}")
                self.enable_wave_capture = False

    def _start_thread(self):
        """Starts the playback thread."""
        self.thread = threading.Thread(target=self.playback_loop, daemon=True)
        self.thread.start()
        logger.info("Playback thread started.")

    def start(self):
        """
        Starts the audio playback stream and initializes necessary components.
        """
        with self.lock:
            if self.is_running:
                logger.warning("AudioPlayer is already running.")
                return

            # ensure the pyaudio instance is initialized
            if self.pyaudio_instance is None:
                self.pyaudio_instance = pyaudio.PyAudio()

            try:
                self.stream = self.pyaudio_instance.open(
                    format=FORMAT,
                    channels=CHANNELS,
                    rate=self.sample_rate,
                    output=True,
                    frames_per_buffer=FRAMES_PER_BUFFER,
                    output_device_index=self.output_device_index
                )
                logger.info(f"AudioPlayer started at {self.sample_rate}Hz, stream: {self.stream}")

                self.is_running = True
                self.stop_event.clear()
                self.playback_complete_event.clear()
                self._start_thread()
                logger.info("AudioPlayer started.")

            except Exception as e:
                logger.error(f"Failed to start AudioPlayer: {e}")
                self.is_running = False
                self.stop_event.set()
                self.playback_complete_event.set()

    def stop(self):
        """
        Stops the audio playback stream and releases resources.
        """
        with self.lock:
            if not self.is_running:
                logger.warning("AudioPlayer is already stopped.")
                return

            self.stop_event.set()
            logger.info("Stop event set. Attempting to stop playback thread.")

            # Wait for playback thread to finish
            if self.thread and self.thread.is_alive():
                self.playback_complete_event.wait(timeout=5)
                self.thread.join(timeout=5)
                logger.info("Playback thread joined.")

            # Stop and close the stream
            if self.stream is not None:
                logger.info(f"Stopping stream: {self.stream}")
                try:
                    if self.stream.is_active():
                        self.stream.stop_stream()
                    self.stream.close()
                    self.stream = None  # Ensure stream reference is cleared
                    logger.info("PyAudio stream stopped and closed.")
                except Exception as e:
                    logger.error(f"Error stopping PyAudio stream: {e}")

            # Close the wave file if enabled
            if self.enable_wave_capture and self.wave_file is not None:
                try:
                    self.wave_file.close()
                    self.wave_file = None
                    logger.info(f"Wave file '{self.output_filename}' closed.")
                except Exception as e:
                    logger.error(f"Error closing wave file: {e}")

            self.is_running = False
            self.stop_event.clear()
            self.playback_complete_event.set()
            logger.info("AudioPlayer stopped and resources released.")

    def playback_loop(self):
        """Main loop that manages the audio playback."""
        logger.debug("Playback loop started.")
        self.playback_complete_event.clear()
        self.initial_buffer_fill()

        # Track playback state more accurately
        currently_playing = False
        empty_queue_count = 0
        max_empty_queue_cycles = 10  # ~1 second of empty queue before stopping

        while not self.stop_event.is_set():
            try:
                data = self.buffer.get(timeout=0.1)
                if data is None:
                    logger.debug("None received from buffer; breaking playback loop.")
                    break

                # Reset empty queue counter when we get data
                empty_queue_count = 0

                # Write data to stream - but check if we're still supposed to be running
                if not self.stop_event.is_set():
                    # Notify that playback is starting if not already playing
                    if not currently_playing:
                        self._notify_playback_state(True)
                        currently_playing = True
                        # Update internal tracking state
                        with self._playback_lock:
                            self._currently_playing = True
                    
                    self._write_data_to_stream(data)

                    with self.buffer_lock:
                        self.buffers_played += 1
                    logger.debug(f"Audio played successfully. Buffers played count: {self.buffers_played}")

            except queue.Empty:
                logger.debug("Playback queue empty; waiting for data.")
                
                if currently_playing:
                    empty_queue_count += 1
                    
                    # If queue has been empty for too long, assume playback is done
                    if empty_queue_count >= max_empty_queue_cycles:
                        logger.debug("Queue empty for extended period - stopping playback")
                        self._notify_playback_state(False)
                        currently_playing = False
                        # Update internal tracking state
                        with self._playback_lock:
                            self._currently_playing = False
                        empty_queue_count = 0
                
                continue
            except Exception as e:
                logger.error(f"Unexpected error in playback loop: {e}")
                break  # Exit loop on unexpected errors

        # Notify that playback has stopped
        if currently_playing:
            self._notify_playback_state(False)
        
        # Update internal tracking state
        with self._playback_lock:
            self._currently_playing = False
        logger.info("Playback loop exiting.")
        self.playback_complete_event.set()

    def enqueue_audio_data(self, audio_data: bytes):
        """Queues data for playback."""
        # Auto-detect sample rate from first chunk if enabled
        if hasattr(self, '_auto_detect_enabled') and self._auto_detect_enabled and len(audio_data) > 200:
            detected_rate = self.auto_detect_sample_rate(audio_data)
            if detected_rate != self.sample_rate:
                logger.info(f"🔄 Auto-detected different sample rate: {detected_rate}Hz")
                self.update_sample_rate(detected_rate)
                self._auto_detect_enabled = False  # Only detect once
        
        try:
            self.buffer.put_nowait(audio_data)
            logger.debug(f"Enqueued audio data: {len(audio_data)} bytes. Queue size: {self.buffer.qsize()}")
        except queue.Full:
            logger.warning("Queue is full; dropping audio data.")

    def enable_auto_sample_rate_detection(self):
        """Enable automatic sample rate detection from incoming audio."""
        self._auto_detect_enabled = True
        logger.info("Auto sample rate detection enabled")

    def validate_audio_format(self, audio_data: bytes) -> bool:
        """Validate that audio data format matches expected format."""
        # Check if data length is reasonable for 16-bit PCM
        if len(audio_data) % 2 != 0:
            logger.warning("Audio data length is odd (not 16-bit aligned)")
            return False
        
        # Check for reasonable amplitude range
        try:
            samples = np.frombuffer(audio_data, dtype=np.int16)
            max_amplitude = np.max(np.abs(samples))
            
            # More accurate clipping detection
            # Count how many samples are at maximum value
            max_value_count = np.sum(np.abs(samples) >= 32767)
            total_samples = len(samples)
            
            # Only flag as clipped if many consecutive samples are at max value
            # This indicates true digital clipping, not just loud audio
            if max_value_count > 0:
                clipping_percentage = (max_value_count / total_samples) * 100
                if clipping_percentage > 5:  # More than 5% of samples at max value
                    logger.warning(f"Audio may be clipped - {clipping_percentage:.1f}% of samples at maximum value")
                elif clipping_percentage > 1:
                    logger.debug(f"Audio at high level - {clipping_percentage:.1f}% of samples at maximum value")
            
            # Check for very low levels
            if max_amplitude < 100:
                logger.warning("Audio level very low (possible format issue)")
            
            return True
        except Exception as e:
            logger.error(f"Error validating audio format: {e}")
            return False

    def _write_data_to_stream(self, data: bytes):
        """Writes audio data to the PyAudio stream with format validation."""
        # Validate format before playback
        if not self.validate_audio_format(data):
            logger.warning("Audio format validation failed, playing anyway")
        
        try:
            if self.stream:
                self.stream.write(data, exception_on_underflow=False)
                logger.debug("Data written to PyAudio stream.")
            if self.enable_wave_capture and self.wave_file:
                self.wave_file.writeframes(data)
                logger.debug("Data written to wave file.")
        except IOError as e:
            logger.error(f"I/O error during stream write: {e}")
            # Attempt to restart the stream
            try:
                if self.stream and not self.stream.is_stopped():
                    self.stream.stop_stream()
                if self.stream:
                    self.stream.start_stream()
                logger.info("PyAudio stream restarted after I/O error.")
            except Exception as restart_error:
                logger.error(f"Failed to restart PyAudio stream: {restart_error}")
        except Exception as e:
            logger.error(f"Unexpected error during stream write: {e}")

    def initial_buffer_fill(self):
        """Fills the buffer initially to ensure smooth playback start."""
        logger.debug("Starting initial buffer fill.")
        while not self.stop_event.is_set():
            with self.buffer_lock:
                current_size = self.buffer.qsize()
            if current_size >= self.min_buffer_fill:
                logger.debug("Initial buffer fill complete.")
                break
            time.sleep(0.01)  # Sleep briefly to yield control

    def auto_detect_sample_rate(self, audio_data: bytes) -> int:
        """Auto-detect sample rate from audio data length and duration patterns."""
        # Common sample rates for realtime audio
        common_rates = [16000, 22050, 24000, 44100, 48000]
        
        # Try to detect based on common chunk sizes
        data_len = len(audio_data)
        
        # For 16-bit PCM stereo, each sample is 4 bytes (2 channels * 2 bytes each)
        # Check if we have stereo data by examining CHANNELS constant
        bytes_per_sample = 2 * CHANNELS  # 2 bytes per 16-bit sample * number of channels
        samples = data_len // bytes_per_sample
        
        # Common chunk durations (in seconds) - expanded list
        common_durations = [0.02, 0.0213, 0.025, 0.0426, 0.05, 0.1]  # Include more realistic durations
        
        # For very small chunks (< 200 bytes), don't try to detect - use default
        if data_len < 200:
            logger.debug(f"Chunk too small for detection ({data_len} bytes), using default {self.sample_rate}Hz")
            return self.sample_rate
        
        best_match = None
        best_tolerance = float('inf')
        
        for duration in common_durations:
            for rate in common_rates:
                expected_samples = int(rate * duration)
                tolerance = abs(samples - expected_samples)
                
                # Allow larger tolerance for smaller chunks, smaller tolerance for larger chunks
                max_tolerance = max(5, int(samples * 0.05))  # 5% tolerance, minimum 5 samples
                
                if tolerance <= max_tolerance and tolerance < best_tolerance:
                    best_match = rate
                    best_tolerance = tolerance
        
        if best_match:
            logger.info(f"🎯 Auto-detected sample rate: {best_match}Hz")
            logger.debug(f"   Data: {data_len} bytes → {samples} samples ({bytes_per_sample} bytes/sample)")
            logger.debug(f"   Best match: {best_match}Hz with tolerance {best_tolerance}")
            return best_match
        
        # Fallback: Try to infer from common chunk patterns
        # For stereo 24kHz: 1024 bytes = 256 samples = ~10.7ms at 24kHz
        # For stereo 48kHz: 1024 bytes = 256 samples = ~5.3ms at 48kHz
        if bytes_per_sample == 4:  # Stereo
            if 240 <= samples <= 270:  # Around 256 samples for 1024-byte chunks
                logger.info(f"Detected stereo audio from chunk pattern ({samples} samples)")
                # Try to determine if it's 24kHz or 48kHz based on chunk size expectations
                if samples <= 256:
                    return 48000  # Smaller chunks suggest higher sample rate
                else:
                    return 24000
        else:  # Mono
            if 500 <= samples <= 520:  # Allow some tolerance around 512 samples
                logger.info(f"Detected 24kHz mono from common chunk pattern ({samples} samples)")
                return 24000
        
        # Fallback to default
        logger.warning(f"Could not auto-detect sample rate from {samples} samples, using default {self.sample_rate}Hz")
        return self.sample_rate

    def update_sample_rate(self, new_rate: int):
        """Update the sample rate and restart stream if necessary."""
        if new_rate != self.sample_rate:
            logger.info(f"Updating sample rate from {self.sample_rate}Hz to {new_rate}Hz")
            self.sample_rate = new_rate
            
            # Restart stream with new sample rate if running
            if self.is_running and self.stream:
                try:
                    was_active = self.stream.is_active()
                    self.stream.stop_stream()
                    self.stream.close()
                    
                    self.stream = self.pyaudio_instance.open(
                        format=FORMAT,
                        channels=CHANNELS,
                        rate=self.sample_rate,
                        output=True,
                        frames_per_buffer=FRAMES_PER_BUFFER,
                        output_device_index=self.output_device_index
                    )
                    
                    if was_active:
                        self.stream.start_stream()
                    
                    logger.info(f"Audio stream restarted with new sample rate: {self.sample_rate}Hz")
                except Exception as e:
                    logger.error(f"Failed to restart stream with new sample rate: {e}")

    def is_audio_playing(self) -> bool:
        """Checks if audio is currently playing."""
        with self.buffer_lock:
            buffer_not_empty = not self.buffer.empty()
        
        # Check the internal playing state
        with self._playback_lock:
            currently_playing = self._currently_playing
        
        # Check if the audio thread is actually running and playing
        thread_running = self.thread and self.thread.is_alive() and self.is_running
        
        # Audio is playing if we're actively playing AND there's data in buffer
        # OR if we're still processing the last bit of audio through the stream
        is_playing = (buffer_not_empty or currently_playing) and thread_running
        
        logger.debug(f"Checking if audio is playing: Currently playing = {currently_playing}, "
                     f"Buffer not empty = {buffer_not_empty}, Thread running = {thread_running}, "
                     f"Is playing = {is_playing}")
        return is_playing

    def drain_and_restart(self):
        """Resets the playback state and clears the audio buffer without stopping playback."""
        with self.buffer_lock:
            logger.info("Draining and restarting playback state.")
            self._clear_buffer()
            self.buffers_played = 0
            self.min_buffer_fill = self.initial_min_buffer_fill
            logger.debug("Playback state reset and buffer cleared.")

    def clear_buffer_completely(self):
        """Completely clears the audio buffer and resets state. Use before new audio."""
        with self.buffer_lock:
            logger.info("Completely clearing audio buffer and resetting state.")
            self._clear_buffer()
            self.buffers_played = 0
            self.min_buffer_fill = self.initial_min_buffer_fill
            # Also signal any waiting processes
            if hasattr(self, 'playback_complete_event'):
                self.playback_complete_event.clear()
        
        # Reset playback state for interruption support
        with self._playback_lock:
            self._currently_playing = False
            
        logger.debug("Audio buffer completely cleared and state reset.")

    def _clear_buffer(self):
        """Clears all pending audio data from the buffer."""
        cleared_items = 0
        while not self.buffer.empty():
            try:
                self.buffer.get_nowait()
                cleared_items += 1
            except queue.Empty:
                break
        logger.debug(f"Cleared {cleared_items} items from the buffer.")

    def close(self):
        """Ensures resources are released by stopping playback and terminating PyAudio."""
        logger.info("Closing AudioPlayer.")
        self.stop()
        # Terminate PyAudio instance when closing
        if self.pyaudio_instance is not None:
            try:
                self.pyaudio_instance.terminate()
                self.pyaudio_instance = None
                logger.info("PyAudio instance terminated.")
            except Exception as e:
                logger.error(f"Error terminating PyAudio instance: {e}")
        logger.info("AudioPlayer resources have been released.")

    def __del__(self):
        """Ensures that resources are released upon deletion."""
        self.close()

    def test_audio_device(self) -> bool:
        """Test if the audio device is working properly."""
        try:
            # Generate a test tone
            duration = 0.5  # seconds
            samples = int(self.sample_rate * duration)
            frequency = 440  # Hz (A4 note)
            
            # Generate sine wave
            t = np.linspace(0, duration, samples, False)
            tone = np.sin(2 * np.pi * frequency * t) * 0.3  # 30% volume
            
            # Convert to int16
            audio_data = (tone * 32767).astype(np.int16).tobytes()
            
            # Try to play the test tone
            if self.stream:
                self.stream.write(audio_data)
                logger.info(f"✅ Audio device test successful at {self.sample_rate}Hz")
                return True
            else:
                logger.error("❌ No audio stream available for testing")
                return False
                
        except Exception as e:
            logger.error(f"❌ Audio device test failed: {e}")
            return False