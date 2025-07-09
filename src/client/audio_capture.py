import wave
import logging
from typing import Optional
from abc import ABC, abstractmethod

import pyaudio
import numpy as np

try:
    from src.client.azure_keyword_recognizer import AzureKeywordRecognizer
    from src.client.vad import VoiceActivityDetector, SileroVoiceActivityDetector
    from src.options.streaming_config import streaming_config, StreamingConfig
    from src.common.colored_logging import get_colored_logger
    from src.client.echo_cancellation import create_echo_canceller
except ImportError:
    # Fallback for relative imports when run as script
    from .azure_keyword_recognizer import AzureKeywordRecognizer
    from .vad import VoiceActivityDetector, SileroVoiceActivityDetector
    from ..options.streaming_config import streaming_config, StreamingConfig
    from .echo_cancellation import create_echo_canceller
    try:
        from ..common.colored_logging import get_colored_logger
    except ImportError:
        def get_colored_logger(name, level=None):
            return logging.getLogger(name)

# Constants for PyAudio Configuration
FORMAT = pyaudio.paInt16
CHANNELS = 1
RATE = 24000  # Default sample rate
FRAMES_PER_BUFFER = 1024

logger = get_colored_logger(__name__)


class AudioCaptureEventHandler(ABC):
    """
    Abstract base class defining the interface for handling audio capture events.
    Any event handler must implement these methods.
    """

    @abstractmethod
    def send_audio_data(self, audio_data: bytes):
        """
        Called to send audio data to the client.

        :param audio_data: Raw audio data in bytes.
        """
        pass

    @abstractmethod
    def on_speech_start(self):
        """
        Called when speech starts.
        """
        pass

    @abstractmethod
    def on_speech_end(self):
        """
        Called when speech ends.
        """
        pass

    @abstractmethod
    def on_keyword_detected(self, result):
        """
        Called when a keyword is detected.

        :param result: The recognition result containing details about the detected keyword.
        """
        pass


class AudioCapture:
    """
    Handles audio input processing, including Voice Activity Detection (VAD)
    and wave file handling using PyAudio. It communicates with an event handler
    to notify about audio data and speech events.
    """

    def __init__(
        self,
        event_handler: AudioCaptureEventHandler,
        sample_rate: int = RATE,
        channels: int = CHANNELS,
        frames_per_buffer: int = FRAMES_PER_BUFFER,
        buffer_duration_sec: float = 1.5,  # Increased to capture more pre-speech audio
        cross_fade_duration_ms: int = 20,
        vad_parameters: Optional[dict] = None,
        enable_wave_capture: bool = False,
        keyword_model_file: Optional[str] = None,
        streaming_mode: bool = False,  # Enable streaming mode
        config: Optional[StreamingConfig] = None,  # Optional config override
        input_device_index: Optional[int] = None,  # Specify input device index
        enable_echo_cancellation: bool = True,  # Enable echo cancellation by default
        echo_cancellation_type: str = "simple"  # Type of echo cancellation
    ):
        """
        Initializes the AudioCapture instance.

        :param event_handler: An instance of AudioCaptureEventHandler to handle callbacks.
        :param sample_rate: Sampling rate for audio capture.
        :param channels: Number of audio channels.
        :param frames_per_buffer: Number of frames per buffer.
        :param buffer_duration_sec: Duration of the internal audio buffer in seconds.
        :param cross_fade_duration_ms: Duration for cross-fading in milliseconds.
        :param vad_parameters: Parameters for VoiceActivityDetector.
        :param enable_wave_capture: Flag to enable wave file capture.
        :param keyword_model_file: Path to the keyword recognition model file.
        :param streaming_mode: If True, streams audio continuously instead of buffering
        :param config: Optional config override
        :param input_device_index: Specific input device index to use. None for default.
        :param enable_echo_cancellation: Enable echo cancellation to prevent feedback
        :param echo_cancellation_type: Type of echo cancellation ("simple" or "adaptive")
        """
        self.event_handler = event_handler
        self.sample_rate = sample_rate
        self.channels = channels
        self.frames_per_buffer = frames_per_buffer
        self.cross_fade_duration_ms = cross_fade_duration_ms
        self.enable_wave_capture = enable_wave_capture
        self.input_device_index = input_device_index
        
        # Initialize echo cancellation
        self.enable_echo_cancellation = enable_echo_cancellation
        if self.enable_echo_cancellation:
            self.echo_canceller = create_echo_canceller(
                cancellation_type=echo_cancellation_type,
                sample_rate=sample_rate
            )
            logger.info(f"Echo cancellation enabled: {echo_cancellation_type}")
        else:
            self.echo_canceller = None
            logger.info("Echo cancellation disabled")
        
        # Use provided config or default
        self.config = config or streaming_config
        
        self.streaming_mode = streaming_mode
        self._streaming_active = False

        # For streaming mode, use configuration values instead of hardcoded ones
        if self.streaming_mode:
            self.streaming_chunk_duration_ms = self.config.chunk_duration_ms
            self.streaming_chunk_size = int(self.sample_rate * self.streaming_chunk_duration_ms / 1000)
            self.streaming_buffer = np.zeros(self.streaming_chunk_size, dtype=np.int16)
            self.streaming_buffer_pointer = 0
            logger.info(f"Streaming mode enabled - chunk size: {self.streaming_chunk_size} samples ({self.streaming_chunk_duration_ms}ms)")

        self.vad = None
        self.speech_started = False

        self.wave_file = None
        self.pyaudio_instance = pyaudio.PyAudio()
        self.stream = None

        # Keyword recognition buffer - accumulate larger chunks
        self.keyword_buffer_duration = 3.0  # 3 seconds for keyword recognition
        self.keyword_buffer_size = int(self.keyword_buffer_duration * self.sample_rate)
        self.keyword_buffer = np.zeros(self.keyword_buffer_size, dtype=np.int16)
        self.keyword_buffer_pointer = 0
        self.keyword_process_interval = int(0.5 * self.sample_rate)  # Process every 0.5 seconds
        self.samples_since_last_keyword_check = 0

        logger.debug(f"Keyword buffer configuration:")
        logger.debug(f"  - Buffer duration: {self.keyword_buffer_duration}s")
        logger.debug(f"  - Buffer size: {self.keyword_buffer_size} samples")
        logger.debug(f"  - Process interval: {self.keyword_process_interval} samples")
        logger.debug(f"  - Chunk size: {self.frames_per_buffer} samples ({self.frames_per_buffer/self.sample_rate*1000:.1f}ms)")

        if vad_parameters is not None:
            try:
                if "model_path" in vad_parameters and isinstance(vad_parameters["model_path"], str) and vad_parameters["model_path"].strip():
                    self.vad = SileroVoiceActivityDetector(**vad_parameters)
                else:
                    self.vad = VoiceActivityDetector(**vad_parameters)
                logger.info(f"VAD module initialized with parameters: {vad_parameters}")
                self.buffer_duration_sec = buffer_duration_sec
                self.buffer_size = int(self.buffer_duration_sec * self.sample_rate)
                self.audio_buffer = np.zeros(self.buffer_size, dtype=np.int16)
                self.buffer_pointer = 0
                self.cross_fade_samples = int((self.cross_fade_duration_ms / 1000) * self.sample_rate)
            except Exception as e:
                logger.error(f"Failed to initialize VAD module: {e}")
                self.vad = None

        self.keyword_recognizer = None
        if keyword_model_file:
            try:
                self.keyword_recognizer = AzureKeywordRecognizer(
                    model_file=keyword_model_file,
                    callback=self._on_keyword_detected,
                    sample_rate=self.sample_rate,
                    channels=self.channels
                )
                logger.info("Keyword recognizer initialized.")
            except Exception as e:
                logger.error(f"Failed to initialize AzureKeywordRecognizer: {e}")

        self.is_running = False

        # Add this flag
        self._keyword_detected_flag = False

    def start(self):
        """
        Starts the audio capture stream and initializes necessary components.
        """
        if self.is_running:
            logger.warning("AudioCapture is already running.")
            return

        if self.enable_wave_capture:
            try:
                self.wave_file = wave.open("microphone_output.wav", "wb")
                self.wave_file.setnchannels(self.channels)
                self.wave_file.setsampwidth(self.pyaudio_instance.get_sample_size(FORMAT))
                self.wave_file.setframerate(self.sample_rate)
                logger.info("Wave file initialized for capture.")
            except Exception as e:
                logger.error(f"Error opening wave file: {e}")
                self.enable_wave_capture = False

        if self.keyword_recognizer:
            try:
                self.keyword_recognizer.start_recognition()
                logger.info("Keyword recognizer started.")
            except Exception as e:
                logger.error(f"Failed to start AzureKeywordRecognizer: {e}")

        # Ensure the PyAudio instance is initialized
        if not self.pyaudio_instance:
            self.pyaudio_instance = pyaudio.PyAudio()

        try:
            self.stream = self.pyaudio_instance.open(
                format=FORMAT,
                channels=self.channels,
                rate=self.sample_rate,
                input=True,
                frames_per_buffer=self.frames_per_buffer,
                stream_callback=self.handle_input_audio,
                input_device_index=self.input_device_index
            )
            self.stream.start_stream()
            self.is_running = True
            logger.info(f"Audio stream started with input device index: {self.input_device_index}")
        except Exception as e:
            logger.error(f"Failed to initialize PyAudio Input Stream: {e}")
            self.is_running = False
            raise

    def stop(self, terminate: bool = False):
        """
        Stops the audio capture stream and releases all resources.
        """
        if not self.is_running:
            logger.warning("AudioCapture is already stopped.")
            return

        try:
            if self.stream is not None:
                self.stream.stop_stream()
                self.stream.close()
                logger.info("Audio stream stopped and closed.")
        except Exception as e:
            logger.error(f"Error stopping audio stream: {e}")

        if self.keyword_recognizer:
            try:
                self.keyword_recognizer.stop_recognition()
                logger.info("Keyword recognizer stopped.")
            except Exception as e:
                logger.error(f"Error stopping AzureKeywordRecognizer: {e}")

        if self.enable_wave_capture and self.wave_file:
            try:
                self.wave_file.close()
                logger.info("Wave file saved successfully.")
            except Exception as e:
                logger.error(f"Error closing wave file: {e}")

        try:
            if self.pyaudio_instance is not None and terminate:
                self.pyaudio_instance.terminate()
                logger.info("PyAudio terminated.")
        except Exception as e:
            logger.error(f"Error terminating PyAudio: {e}")

        self.is_running = False
        logger.info("AudioCapture has been stopped.")

    def _update_keyword_buffer(self, audio_data: np.ndarray) -> bool:
        """
        Updates the keyword recognition buffer and returns True if it's time to process.
        
        :param audio_data: New audio data to add to the buffer
        :return: True if keyword recognition should be performed
        """
        new_length = len(audio_data)
        
        # Update circular buffer
        if new_length >= self.keyword_buffer_size:
            # If new data is larger than buffer, just take the last part
            self.keyword_buffer[:] = audio_data[-self.keyword_buffer_size:]
            self.keyword_buffer_pointer = 0
            logger.debug("Keyword buffer overwritten with new audio data.")
        else:
            end_space = self.keyword_buffer_size - self.keyword_buffer_pointer
            if new_length <= end_space:
                self.keyword_buffer[self.keyword_buffer_pointer:self.keyword_buffer_pointer + new_length] = audio_data
                self.keyword_buffer_pointer += new_length
            else:
                # Wrap around
                self.keyword_buffer[self.keyword_buffer_pointer:] = audio_data[:end_space]
                remaining = new_length - end_space
                self.keyword_buffer[:remaining] = audio_data[end_space:]
                self.keyword_buffer_pointer = remaining
        
        # Check if it's time to process
        self.samples_since_last_keyword_check += new_length
        if self.samples_since_last_keyword_check >= self.keyword_process_interval:
            self.samples_since_last_keyword_check = 0
            return True
        
        return False

    def _get_keyword_buffer_content(self) -> np.ndarray:
        """
        Gets the current content of the keyword buffer in the correct order.
        
        :return: Ordered audio data from the keyword buffer
        """
        if self.keyword_buffer_pointer == 0:
            return self.keyword_buffer.copy()
        return np.concatenate((
            self.keyword_buffer[self.keyword_buffer_pointer:],
            self.keyword_buffer[:self.keyword_buffer_pointer]
        ))

    def handle_input_audio(self, indata: bytes, frame_count: int, time_info, status):
        """
        Combined callback function for PyAudio input stream.
        Processes incoming audio data, performs VAD, and triggers event handler callbacks.

        :param indata: Incoming audio data in bytes.
        :param frame_count: Number of frames.
        :param time_info: Time information.
        :param status: Status flags.
        :return: Tuple containing None and pyaudio.paContinue.
        """
        if status:
            logger.warning(f"Input Stream Status: {status}")

        try:
            audio_data = np.frombuffer(indata, dtype=np.int16).copy()
            # logger.debug(f"Received audio chunk: {len(audio_data)} samples ({len(audio_data)/self.sample_rate*1000:.1f}ms)")
            
            # Apply echo cancellation if enabled
            if self.enable_echo_cancellation and self.echo_canceller:
                audio_data = self.echo_canceller.process_input_audio(audio_data)
                
        except ValueError as e:
            logger.error(f"Error converting audio data: {e}")
            return (None, pyaudio.paContinue)

        # Process keyword recognition with larger buffers
        if self.keyword_recognizer and not self._keyword_detected_flag:
            try:
                should_process_keyword = self._update_keyword_buffer(audio_data)
                if should_process_keyword:
                    keyword_audio = self._get_keyword_buffer_content()
                    logger.debug(f"Processing keyword recognition with {len(keyword_audio)} samples ({len(keyword_audio)/self.sample_rate:.1f}s)")
                    self.keyword_recognizer.push_audio(keyword_audio)
            except Exception as e:
                logger.error(f"Error processing keyword recognition: {e}")

        if self.vad is None:
            self.event_handler.send_audio_data(indata)
            if self.enable_wave_capture and self.wave_file:
                try:
                    self.wave_file.writeframes(indata)
                except Exception as e:
                    logger.error(f"Error writing to wave file: {e}")
            return (None, pyaudio.paContinue)

        try:
            speech_detected, is_speech = self.vad.process_audio_chunk(audio_data)
            logger.debug(f"VAD result: speech_detected={speech_detected}, is_speech={is_speech}")
        except Exception as e:
            logger.error(f"Error processing VAD: {e}")
            speech_detected, is_speech = False, False

        # CRITICAL FIX: Always update the audio buffer with ALL incoming chunks
        # This ensures we maintain proper historical context AND include speech-triggering chunks
        self.buffer_pointer = self._update_buffer(
            audio_data, self.audio_buffer, self.buffer_pointer, self.buffer_size
        )

        # CRITICAL FIX: Check if keyword was detected recently
        if self._keyword_detected_flag and speech_detected and is_speech:
            logger.info("Keyword was detected and new speech started - treating as conversation")
            self._keyword_detected_flag = False  # Reset the flag
            # Force speech_started to be False so it triggers the speech_start logic
            if not self.speech_started:
                self.speech_started = True  # Set this to trigger the start logic

        if speech_detected or self.speech_started:
            if is_speech:
                if not self.speech_started:
                    logger.info("Speech started")
                    
                    if self.streaming_mode:
                        # In streaming mode, start streaming immediately
                        logger.info("Starting streaming mode")
                        self._streaming_active = True
                        self.event_handler.on_speech_start()
                        self._stream_audio_chunk(audio_data)
                    else:
                        # CRITICAL FIX FOR MISSING FIRST MILLISECONDS:
                        # Get the complete buffer content which now includes the speech-triggering chunk
                        # since we updated the buffer above with the current audio chunk
                        complete_audio = self._get_buffer_content(
                            self.audio_buffer, self.buffer_pointer, self.buffer_size
                        ).copy()

                        # Send the complete audio including pre-speech context + triggering chunk
                        logger.info(f"Sending complete audio to client: {len(complete_audio)} samples ({len(complete_audio)/self.sample_rate:.2f}s)")
                        self.event_handler.on_speech_start()
                        self.event_handler.send_audio_data(complete_audio.tobytes())
                        
                    if self.enable_wave_capture and self.wave_file:
                        try:
                            if self.streaming_mode:
                                self.wave_file.writeframes(audio_data.tobytes())
                            else:
                                self.wave_file.writeframes(complete_audio.tobytes())
                        except Exception as e:
                            logger.error(f"Error writing to wave file: {e}")
                    self.speech_started = True
                else:
                    # Continue processing speech
                    if self.streaming_mode and self._streaming_active:
                        self._stream_audio_chunk(audio_data)
                    else:
                        # Continue sending audio during speech (non-streaming)
                        logger.debug(f"Continuing speech - sending {len(audio_data)} samples")
                        self.event_handler.send_audio_data(audio_data.tobytes())
                        
                    if self.enable_wave_capture and self.wave_file:
                        try:
                            self.wave_file.writeframes(audio_data.tobytes())
                        except Exception as e:
                            logger.error(f"Error writing to wave file: {e}")
            else:
                logger.info("Speech ended")
                if self.streaming_mode:
                    self._streaming_active = False
                    # Flush any remaining audio in streaming buffer
                    self._flush_streaming_buffer()
                self.event_handler.on_speech_end()
                self.speech_started = False
                
                # CRITICAL FIX: Restart keyword recognizer when speech ends
                if self.keyword_recognizer and hasattr(self, '_restart_keyword_recognizer'):
                    try:
                        self.keyword_recognizer.stop_recognition()
                        self.keyword_recognizer.start_recognition()
                        logger.debug("Keyword recognizer restarted after speech ended")
                        self._restart_keyword_recognizer = False
                    except Exception as e:
                        logger.error(f"Error restarting keyword recognizer: {e}")

        return (None, pyaudio.paContinue)

    def _update_buffer(self, new_audio: np.ndarray, buffer: np.ndarray, pointer: int, buffer_size: int) -> int:
        """
        Updates the internal audio buffer with new audio data.

        :param new_audio: New incoming audio data as a NumPy array.
        :param buffer: Internal circular buffer as a NumPy array.
        :param pointer: Current pointer in the buffer.
        :param buffer_size: Total size of the buffer.
        :return: Updated buffer pointer.
        """
        new_length = len(new_audio)
        if new_length >= buffer_size:
            buffer[:] = new_audio[-buffer_size:]
            pointer = 0
            logger.debug("Buffer overwritten with new audio data.")
        else:
            end_space = buffer_size - pointer
            if new_length <= end_space:
                buffer[pointer:pointer + new_length] = new_audio
                pointer += new_length
                # logger.debug(f"Buffer updated. New pointer position: {pointer}")
            else:
                buffer[pointer:] = new_audio[:end_space]
                remaining = new_length - end_space
                buffer[:remaining] = new_audio[end_space:]
                pointer = remaining
                # logger.debug(f"Buffer wrapped around. New pointer position: {pointer}")
        return pointer

    def _get_buffer_content(self, buffer: np.ndarray, pointer: int, buffer_size: int) -> np.ndarray:
        """
        Retrieves the current content of the buffer in the correct order.

        :param buffer: Internal circular buffer as a NumPy array.
        :param pointer: Current pointer in the buffer.
        :param buffer_size: Total size of the buffer.
        :return: Ordered audio data as a NumPy array.
        """
        if pointer == 0:
            logger.debug("Buffer content retrieved without wrapping.")
            return buffer.copy()
        logger.debug("Buffer content retrieved with wrapping.")
        return np.concatenate((buffer[pointer:], buffer[:pointer]))

    def _stream_audio_chunk(self, audio_data: np.ndarray):
        """
        Streams audio data in small chunks for low latency.
        
        :param audio_data: Audio data to stream
        """
        if not self._streaming_active:
            return
            
        # Add new audio to streaming buffer
        data_length = len(audio_data)
        data_pointer = 0
        
        while data_pointer < data_length:
            # Calculate how much space is left in current chunk
            space_left = self.streaming_chunk_size - self.streaming_buffer_pointer
            # Calculate how much data we can copy
            copy_length = min(space_left, data_length - data_pointer)
            
            # Copy data to streaming buffer
            self.streaming_buffer[self.streaming_buffer_pointer:self.streaming_buffer_pointer + copy_length] = \
                audio_data[data_pointer:data_pointer + copy_length]
            
            self.streaming_buffer_pointer += copy_length
            data_pointer += copy_length
            
            # If chunk is full, send it
            if self.streaming_buffer_pointer >= self.streaming_chunk_size:
                chunk_bytes = self.streaming_buffer.tobytes()
                logger.debug(f"Streaming chunk: {len(chunk_bytes)} bytes")
                self.event_handler.send_audio_data(chunk_bytes)
                
                # Reset buffer for next chunk
                self.streaming_buffer_pointer = 0
                self.streaming_buffer.fill(0)
    
    def _flush_streaming_buffer(self):
        """
        Flushes any remaining audio in the streaming buffer.
        """
        if self.streaming_buffer_pointer > 0:
            # Send partial chunk
            partial_chunk = self.streaming_buffer[:self.streaming_buffer_pointer]
            chunk_bytes = partial_chunk.tobytes()
            logger.debug(f"Flushing final chunk: {len(chunk_bytes)} bytes")
            self.event_handler.send_audio_data(chunk_bytes)
            
            # Reset buffer
            self.streaming_buffer_pointer = 0
            self.streaming_buffer.fill(0)

    def _on_keyword_detected(self, result):
        """
        Internal callback when a keyword is detected.
        """
        logger.info(f"Keyword detected with result: {result}")
        
        # CRITICAL FIX: Set a flag to indicate keyword was detected
        # This will be checked in the next speech detection cycle
        self._keyword_detected_flag = True
        
        if self.keyword_recognizer:
            try:
                # Don't restart recognizer immediately - wait for speech to end
                logger.debug("Keyword detected - will restart recognizer after current speech ends")
                self.event_handler.on_keyword_detected(result)
            except Exception as e:
                logger.error(f"Error handling keyword detection: {e}")

    def close(self):
        """
        Closes the audio capture stream and the wave file, releasing all resources.
        """
        self.stop(terminate=True)
        logger.info("AudioCapture resources have been released.")

    def __del__(self):
        self.close()



