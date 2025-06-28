import pyttsx3
import asyncio
import tempfile
import os
import logging
from typing import Optional
import threading
import wave
import struct
import subprocess
import platform

logger = logging.getLogger(__name__)


class BasicTTS:
    """Basic Text-to-Speech using pyttsx3 (offline) with proper audio handling."""
    
    def __init__(self, rate: int = 150, volume: float = 0.9, voice_index: int = 0):
        """
        Initialize TTS engine.
        
        Args:
            rate: Speech rate (words per minute)
            volume: Volume level (0.0 to 1.0)
            voice_index: Voice to use (0 for default, 1 for alternative if available)
        """
        self.rate = rate
        self.volume = volume
        self.voice_index = voice_index
        self._engine_lock = threading.Lock()
        logger.info(f"Initializing BasicTTS with rate={rate}, volume={volume}")
    
    def _create_fresh_engine(self):
        """Create a fresh TTS engine instance."""
        try:
            # Use a more robust engine initialization
            import pyttsx3
            
            # Try to create engine with specific driver for macOS
            if platform.system() == "Darwin":
                try:
                    # Use the nsss driver on macOS
                    engine = pyttsx3.init('nsss')
                except:
                    # Fall back to default if nsss fails
                    engine = pyttsx3.init()
            else:
                engine = pyttsx3.init()
            
            # Set properties
            engine.setProperty('rate', self.rate)
            engine.setProperty('volume', self.volume)
            
            # Set voice
            voices = engine.getProperty('voices')
            if voices and len(voices) > self.voice_index:
                engine.setProperty('voice', voices[self.voice_index].id)
                logger.debug(f"Using voice: {voices[self.voice_index].name}")
            else:
                logger.warning(f"Voice index {self.voice_index} not available, using default")
            
            return engine
            
        except Exception as e:
            logger.error(f"Failed to create TTS engine: {e}")
            return None
    
    async def text_to_audio_bytes(self, text: str) -> bytes:
        """
        Convert text to audio bytes with proper format handling.
        
        Args:
            text: Text to convert to speech
            
        Returns:
            Audio bytes in PCM 16-bit 24kHz mono format
        """
        if not text or not text.strip():
            logger.warning("Empty text provided to TTS")
            return b''
        
        logger.info(f"🔊 Converting to speech: '{text[:100]}{'...' if len(text) > 100 else ''}'")
        
        try:
            # Use thread-safe generation
            with self._engine_lock:
                audio_data = await self._generate_speech_threadsafe(text)
            
            if not audio_data:
                logger.error("TTS generation failed")
                return b''
            
            # Convert to proper format
            pcm_data = self._convert_to_target_format(audio_data)
            
            if pcm_data:
                logger.info(f"✅ Generated {len(pcm_data)} bytes of PCM audio")
                return pcm_data
            else:
                logger.error("Audio format conversion failed")
                return b''
                
        except Exception as e:
            logger.error(f"Error in text_to_audio_bytes: {e}")
            return b''
    
    async def _generate_speech_threadsafe(self, text: str) -> bytes:
        """Generate speech in a thread-safe manner."""
        result_container = {'audio_data': None, 'error': None}
        
        def generate_speech():
            try:
                # Create a fresh engine for each request to avoid state issues
                engine = self._create_fresh_engine()
                if not engine:
                    result_container['error'] = "Failed to create TTS engine"
                    return
                
                # Create temporary file
                with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as temp_file:
                    temp_filename = temp_file.name
                
                try:
                    # Generate speech
                    engine.save_to_file(text, temp_filename)
                    engine.runAndWait()
                    
                    # Read the generated audio file
                    if os.path.exists(temp_filename) and os.path.getsize(temp_filename) > 0:
                        with open(temp_filename, 'rb') as f:
                            result_container['audio_data'] = f.read()
                        logger.debug(f"Generated audio file: {len(result_container['audio_data'])} bytes")
                    else:
                        result_container['error'] = "TTS did not generate audio file or file is empty"
                        
                finally:
                    # Clean up
                    try:
                        engine.stop()
                        del engine
                    except:
                        pass
                    
                    if os.path.exists(temp_filename):
                        os.unlink(temp_filename)
                        
            except Exception as e:
                result_container['error'] = f"TTS generation error: {e}"
        
        # Run in thread with timeout
        thread = threading.Thread(target=generate_speech, daemon=True)
        thread.start()
        thread.join(timeout=15)  # 15 second timeout
        
        if thread.is_alive():
            logger.error("TTS generation timed out")
            return b''
        
        if result_container['error']:
            logger.error(result_container['error'])
            return b''
        
        return result_container['audio_data'] or b''
    
    def _convert_to_target_format(self, wav_data: bytes) -> bytes:
        """Convert WAV data to target PCM format (24kHz, 16-bit, mono)."""
        try:
            # First, let's check if this is actually a WAV file
            if not wav_data.startswith(b'RIFF'):
                logger.warning("Audio data doesn't start with RIFF header, treating as raw audio")
                # If it's not a WAV file, assume it's already raw PCM and try basic conversion
                return self._handle_raw_audio(wav_data)
            
            # Save WAV data to temp file for processing
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as temp_file:
                temp_file.write(wav_data)
                input_filename = temp_file.name
            
            try:
                # Read WAV file and get audio properties
                with wave.open(input_filename, 'rb') as wav_file:
                    frames = wav_file.readframes(wav_file.getnframes())
                    sample_rate = wav_file.getframerate()
                    channels = wav_file.getnchannels()
                    sample_width = wav_file.getsampwidth()
                    
                    logger.debug(f"Input audio: {sample_rate}Hz, {channels}ch, {sample_width*8}bit")
                
                # Convert to target format if needed
                target_rate = 24000
                target_channels = 1
                target_width = 2  # 16-bit
                
                if sample_rate == target_rate and channels == target_channels and sample_width == target_width:
                    logger.debug("Audio already in target format")
                    return frames
                
                # Use ffmpeg for conversion if available, otherwise use basic conversion
                converted_data = self._convert_with_ffmpeg(input_filename, target_rate, target_channels, target_width)
                
                if converted_data:
                    return converted_data
                else:
                    # Fallback to basic conversion
                    return self._basic_audio_conversion(frames, sample_rate, channels, sample_width, 
                                                     target_rate, target_channels, target_width)
                
            finally:
                if os.path.exists(input_filename):
                    os.unlink(input_filename)
                    
        except Exception as e:
            logger.error(f"Error converting audio format: {e}")
            # Try to handle as raw audio if WAV parsing fails
            return self._handle_raw_audio(wav_data)
    
    def _handle_raw_audio(self, audio_data: bytes) -> bytes:
        """Handle audio data that might not be in WAV format."""
        try:
            # Assume it's raw PCM and try basic processing
            logger.debug(f"Handling {len(audio_data)} bytes as raw audio")
            
            # If it's a reasonable size for 16-bit audio, assume it's already in a usable format
            if len(audio_data) > 0 and len(audio_data) % 2 == 0:
                # Treat as 16-bit samples
                return audio_data
            else:
                logger.warning("Raw audio data has unexpected size")
                return audio_data
                
        except Exception as e:
            logger.error(f"Error handling raw audio: {e}")
            return audio_data
    
    def _convert_with_ffmpeg(self, input_file: str, target_rate: int, target_channels: int, target_width: int) -> bytes:
        """Convert audio using ffmpeg if available."""
        try:
            # Create output temp file
            with tempfile.NamedTemporaryFile(suffix=".raw", delete=False) as temp_file:
                output_filename = temp_file.name
            
            # Build ffmpeg command
            cmd = [
                'ffmpeg', '-y', '-i', input_file,
                '-ar', str(target_rate),
                '-ac', str(target_channels),
                '-f', 's16le',  # 16-bit little-endian PCM
                '-acodec', 'pcm_s16le',
                output_filename
            ]
            
            # Run ffmpeg
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
            
            if result.returncode == 0 and os.path.exists(output_filename):
                with open(output_filename, 'rb') as f:
                    converted_data = f.read()
                
                os.unlink(output_filename)
                logger.debug(f"Converted audio with ffmpeg: {len(converted_data)} bytes")
                return converted_data
            else:
                logger.debug("ffmpeg conversion failed, using fallback")
                if os.path.exists(output_filename):
                    os.unlink(output_filename)
                return b''
                
        except (subprocess.TimeoutExpired, FileNotFoundError, subprocess.CalledProcessError):
            logger.debug("ffmpeg not available or failed, using fallback conversion")
            return b''
        except Exception as e:
            logger.debug(f"ffmpeg conversion error: {e}")
            return b''
    
    def _basic_audio_conversion(self, frames: bytes, src_rate: int, src_channels: int, src_width: int,
                               target_rate: int, target_channels: int, target_width: int) -> bytes:
        """Basic audio format conversion without external dependencies."""
        try:
            # Convert bytes to samples
            if src_width == 1:
                fmt = 'B'  # unsigned 8-bit
                samples = struct.unpack(f'<{len(frames)}B', frames)
                samples = [(s - 128) * 256 for s in samples]  # Convert to signed 16-bit range
            elif src_width == 2:
                fmt = 'h'  # signed 16-bit
                samples = list(struct.unpack(f'<{len(frames)//2}h', frames))
            elif src_width == 4:
                fmt = 'i'  # signed 32-bit
                samples = struct.unpack(f'<{len(frames)//4}i', frames)
                samples = [s // 65536 for s in samples]  # Convert to 16-bit range
            else:
                logger.error(f"Unsupported sample width: {src_width}")
                return frames
            
            # Convert stereo to mono if needed
            if src_channels == 2 and target_channels == 1:
                mono_samples = []
                for i in range(0, len(samples), 2):
                    if i + 1 < len(samples):
                        mono_samples.append((samples[i] + samples[i + 1]) // 2)
                    else:
                        mono_samples.append(samples[i])
                samples = mono_samples
            
            # Simple resampling (basic linear interpolation)
            if src_rate != target_rate:
                ratio = target_rate / src_rate
                new_length = int(len(samples) * ratio)
                resampled = []
                
                for i in range(new_length):
                    src_index = i / ratio
                    src_index_int = int(src_index)
                    
                    if src_index_int >= len(samples) - 1:
                        resampled.append(samples[-1])
                    else:
                        # Linear interpolation
                        frac = src_index - src_index_int
                        sample = samples[src_index_int] * (1 - frac) + samples[src_index_int + 1] * frac
                        resampled.append(int(sample))
                
                samples = resampled
            
            # Ensure samples are in 16-bit range
            samples = [max(-32768, min(32767, int(s))) for s in samples]
            
            # Convert back to bytes (16-bit signed)
            converted_frames = struct.pack(f'<{len(samples)}h', *samples)
            
            logger.debug(f"Basic conversion: {len(frames)} -> {len(converted_frames)} bytes")
            return converted_frames
            
        except Exception as e:
            logger.error(f"Basic audio conversion error: {e}")
            return frames  # Return original if conversion fails


class MacOSTTS:
    """macOS system TTS using the 'say' command - often more reliable than pyttsx3."""
    
    def __init__(self, voice: str = "Alex", rate: int = 200):
        """
        Initialize macOS TTS.
        
        Args:
            voice: Voice name (Alex, Samantha, Victoria, etc.)
            rate: Speaking rate (words per minute)
        """
        self.voice = voice
        self.rate = rate
        
        # Check if we're on macOS and 'say' command is available
        self.available = platform.system() == "Darwin"
        if self.available:
            try:
                # Test if 'say' command exists
                result = subprocess.run(['which', 'say'], capture_output=True, timeout=5)
                self.available = result.returncode == 0
                if self.available:
                    logger.info("macOS 'say' command found and available")
                else:
                    logger.info("macOS 'say' command not found")
            except Exception as e:
                logger.debug(f"Error checking 'say' command: {e}")
                self.available = False
        
        logger.info(f"macOS TTS available: {self.available}")
    
    async def text_to_audio_bytes(self, text: str) -> bytes:
        """Convert text to audio using macOS 'say' command."""
        if not self.available:
            logger.error("macOS TTS not available")
            return b''
        
        if not text or not text.strip():
            logger.warning("Empty text provided to macOS TTS")
            return b''
        
        try:
            # Create temporary file for raw audio
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as temp_file:
                temp_filename = temp_file.name
            
            # Use 'say' command to generate audio
            cmd = [
                "say",
                "-v", self.voice,
                "-r", str(self.rate),
                "-o", temp_filename,
                "--data-format=LEF32@24000",  # 32-bit float, 24kHz
                text
            ]
            
            logger.debug(f"Running macOS say command: {' '.join(cmd[:6])}...")
            
            # Run the command with timeout
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            try:
                stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=15)
            except asyncio.TimeoutError:
                process.kill()
                logger.error("macOS TTS generation timed out")
                return b''
            
            if process.returncode != 0:
                logger.error(f"'say' command failed: {stderr.decode()}")
                return b''
            
            # Read and convert the generated audio file
            if os.path.exists(temp_filename) and os.path.getsize(temp_filename) > 0:
                # Convert the audio to target format
                pcm_data = self._convert_macos_audio(temp_filename)
                
                # Clean up temp file
                os.unlink(temp_filename)
                
                if pcm_data:
                    logger.info(f"Generated {len(pcm_data)} bytes with macOS TTS")
                    return pcm_data
                else:
                    logger.error("Failed to convert macOS TTS audio")
                    return b''
            else:
                logger.error("macOS TTS did not generate audio file")
                return b''
                
        except Exception as e:
            logger.error(f"macOS TTS error: {e}")
            return b''
    
    def _convert_macos_audio(self, input_file: str) -> bytes:
        """Convert macOS TTS output to target format."""
        try:
            # Try ffmpeg first
            with tempfile.NamedTemporaryFile(suffix=".raw", delete=False) as temp_file:
                output_file = temp_file.name
            
            cmd = [
                'ffmpeg', '-y', '-i', input_file,
                '-ar', '24000',
                '-ac', '1',
                '-f', 's16le',
                '-acodec', 'pcm_s16le',
                output_file
            ]
            
            try:
                result = subprocess.run(cmd, capture_output=True, timeout=10)
                
                if result.returncode == 0 and os.path.exists(output_file):
                    with open(output_file, 'rb') as f:
                        converted_data = f.read()
                    
                    os.unlink(output_file)
                    return converted_data
                    
            except (subprocess.TimeoutExpired, FileNotFoundError):
                pass
            
            # Fallback: try to read as WAV
            try:
                with wave.open(input_file, 'rb') as wav_file:
                    frames = wav_file.readframes(wav_file.getnframes())
                    sample_rate = wav_file.getframerate()
                    channels = wav_file.getnchannels()
                    sample_width = wav_file.getsampwidth()
                    
                    # If it's already in the right format, return as-is
                    if sample_rate == 24000 and channels == 1 and sample_width == 2:
                        return frames
                    
                    # Otherwise, use basic conversion
                    return self._basic_resample(frames, sample_rate, channels, sample_width)
                    
            except Exception as e:
                logger.debug(f"WAV reading failed: {e}")
                
            # If all else fails, try to read the raw file
            with open(input_file, 'rb') as f:
                return f.read()
                
        except Exception as e:
            logger.error(f"Error converting macOS audio: {e}")
            return b''
    
    def _basic_resample(self, frames: bytes, src_rate: int, src_channels: int, src_width: int) -> bytes:
        """Basic resampling for macOS audio."""
        try:
            # This is a simplified version - you might want to use the full conversion from BasicTTS
            if src_width == 2:  # 16-bit
                samples = struct.unpack(f'<{len(frames)//2}h', frames)
            else:
                return frames  # Return as-is if not 16-bit
                
            # Convert stereo to mono if needed
            if src_channels == 2:
                mono_samples = []
                for i in range(0, len(samples), 2):
                    if i + 1 < len(samples):
                        mono_samples.append((samples[i] + samples[i + 1]) // 2)
                    else:
                        mono_samples.append(samples[i])
                samples = mono_samples
            
            # Simple resampling to 24kHz
            if src_rate != 24000:
                ratio = 24000 / src_rate
                new_length = int(len(samples) * ratio)
                resampled = []
                
                for i in range(new_length):
                    src_index = int(i / ratio)
                    if src_index < len(samples):
                        resampled.append(samples[src_index])
                    else:
                        resampled.append(0)
                
                samples = resampled
            
            # Convert back to bytes
            return struct.pack(f'<{len(samples)}h', *samples)
            
        except Exception as e:
            logger.error(f"Basic resampling error: {e}")
            return frames


class SimpleMockTTS:
    """Simple mock TTS that generates audio proportional to text length - for testing."""
    
    def __init__(self, **kwargs):
        """Initialize mock TTS."""
        self.sample_rate = 24000
        self.available = True
        logger.info("Initialized SimpleMockTTS for testing")
    
    async def text_to_audio_bytes(self, text: str) -> bytes:
        """Generate mock audio proportional to text length."""
        if not text or not text.strip():
            return b''
        
        try:
            # Simulate processing time
            await asyncio.sleep(0.1)
            
            # Generate audio duration based on text length (approx 150 WPM)
            words = len(text.split())
            duration_seconds = max(0.5, words * 0.4)  # ~0.4 seconds per word
            samples = int(self.sample_rate * duration_seconds)
            
            # Generate a simple tone instead of silence for testing
            audio_samples = []
            frequency = 440  # A4 note
            
            for i in range(samples):
                # Create a simple sine wave with fade in/out
                t = i / self.sample_rate
                fade_duration = min(0.1, duration_seconds / 4)  # Fade duration
                
                # Fade in/out envelope
                if t < fade_duration:
                    amplitude = t / fade_duration
                elif t > duration_seconds - fade_duration:
                    amplitude = (duration_seconds - t) / fade_duration
                else:
                    amplitude = 1.0
                
                # Generate sine wave sample
                sample = int(amplitude * 0.1 * 32767 * 
                           (1 + 0.5 * (i % 100) / 100) *  # Add some variation
                           (0.5 + 0.5 * ((i // 1000) % 2)))  # Add some rhythm
                
                # Clamp to 16-bit range
                sample = max(-32768, min(32767, sample))
                audio_samples.append(sample)
            
            # Convert to bytes
            audio_bytes = struct.pack(f'<{len(audio_samples)}h', *audio_samples)
            
            logger.info(f"Generated {len(audio_bytes)} bytes of mock audio ({duration_seconds:.1f}s)")
            return audio_bytes
            
        except Exception as e:
            logger.error(f"Mock TTS error: {e}")
            return b''


class GTTSBasicTTS:
    """Basic TTS using gTTS (requires internet but free)."""
    
    def __init__(self, lang: str = 'en', slow: bool = False):
        """
        Initialize gTTS.
        
        Args:
            lang: Language code (e.g., 'en', 'es', 'fr')
            slow: Whether to speak slowly
        """
        self.lang = lang
        self.slow = slow
        
        try:
            from gtts import gTTS
            self.gtts_available = True
        except ImportError:
            logger.warning("gTTS not available. Install with: pip install gtts")
            self.gtts_available = False
    
    async def text_to_audio_bytes(self, text: str) -> bytes:
        """Convert text to audio bytes using gTTS."""
        if not self.gtts_available:
            logger.error("gTTS not available")
            return b''
        
        try:
            from gtts import gTTS
            import io
            
            # Create gTTS object
            tts = gTTS(text=text, lang=self.lang, slow=self.slow)
            
            # Save to bytes buffer
            mp3_buffer = io.BytesIO()
            tts.write_to_fp(mp3_buffer)
            mp3_data = mp3_buffer.getvalue()
            
            # Convert MP3 to WAV/PCM (requires pydub)
            pcm_data = await self._mp3_to_pcm(mp3_data)
            
            logger.info(f"Generated {len(pcm_data)} bytes of audio with gTTS")
            return pcm_data
            
        except Exception as e:
            logger.error(f"gTTS error: {e}")
            return b''
    
    async def _mp3_to_pcm(self, mp3_data: bytes) -> bytes:
        """Convert MP3 to PCM using pydub."""
        try:
            from pydub import AudioSegment
            import io
            
            # Load MP3 from bytes
            audio = AudioSegment.from_mp3(io.BytesIO(mp3_data))
            
            # Convert to 24kHz mono 16-bit (format expected by the server)
            audio = audio.set_frame_rate(24000).set_channels(1).set_sample_width(2)
            
            # Export as raw PCM
            return audio.raw_data
            
        except ImportError:
            logger.warning("pydub not available for MP3 conversion. Install with: pip install pydub")
            return mp3_data
        except Exception as e:
            logger.error(f"MP3 to PCM conversion error: {e}")
            return mp3_data


# Factory function for easy TTS selection
def create_basic_tts(engine: str = "auto", **kwargs):
    """
    Create a TTS engine.
    
    Args:
        engine: 'auto', 'macos', 'pyttsx3', 'gtts', or 'mock'
        **kwargs: Engine-specific parameters
        
    Returns:
        TTS engine instance
    """
    if engine == "auto":
        # Auto-select the best engine for the platform
        logger.info("Auto-selecting TTS engine...")
        
        # Try macOS TTS first if on macOS
        if platform.system() == "Darwin":
            logger.info("Trying macOS TTS...")
            # Filter kwargs for macOS TTS
            macos_kwargs = {k: v for k, v in kwargs.items() if k in ['voice', 'rate']}
            macos_tts = MacOSTTS(**macos_kwargs)
            if macos_tts.available:
                logger.info("✅ Selected macOS TTS")
                return macos_tts
            else:
                logger.info("❌ macOS TTS not available")
        
        # Try pyttsx3 next
        logger.info("Trying pyttsx3...")
        try:
            # Filter kwargs for pyttsx3
            pyttsx3_kwargs = {k: v for k, v in kwargs.items() if k in ['rate', 'volume', 'voice_index']}
            pyttsx3_tts = BasicTTS(**pyttsx3_kwargs)
            # Test if it can create an engine
            test_engine = pyttsx3_tts._create_fresh_engine()
            if test_engine:
                test_engine.stop()
                del test_engine
                logger.info("✅ Selected pyttsx3 TTS")
                return pyttsx3_tts
            else:
                logger.info("❌ pyttsx3 engine creation failed")
        except Exception as e:
            logger.info(f"❌ pyttsx3 failed: {e}")
        
        # Fall back to mock TTS for testing
        logger.warning("⚠️  Falling back to SimpleMockTTS for testing")
        return SimpleMockTTS(**kwargs)
        
    elif engine == "macos":
        return MacOSTTS(**kwargs)
    elif engine == "pyttsx3":
        return BasicTTS(**kwargs)
    elif engine == "gtts":
        return GTTSBasicTTS(**kwargs)
    elif engine == "mock":
        return SimpleMockTTS(**kwargs)
    else:
        logger.error(f"Unknown TTS engine: {engine}")
        return None


def test_tts_engines():
    """Test all available TTS engines."""
    import asyncio
    
    async def test_engine(name, engine):
        if not engine:
            print(f"❌ {name}: Not available")
            return
        
        try:
            test_text = "Hello, this is a test of the text to speech engine."
            audio_data = await engine.text_to_audio_bytes(test_text)
            
            if audio_data and len(audio_data) > 0:
                print(f"✅ {name}: Working ({len(audio_data)} bytes generated)")
                
                # Save test file
                with open(f"test_{name.lower()}_output.raw", "wb") as f:
                    f.write(audio_data)
                print(f"   Saved test output to test_{name.lower()}_output.raw")
            else:
                print(f"❌ {name}: Failed to generate audio")
                
        except Exception as e:
            print(f"❌ {name}: Error - {e}")
    
    async def run_tests():
        print("🧪 Testing TTS Engines")
        print("=" * 30)
        
        # Test macOS TTS
        macos_engine = create_basic_tts("macos")
        await test_engine("macOS TTS", macos_engine)
        
        # Test pyttsx3
        pyttsx3_engine = create_basic_tts("pyttsx3")
        await test_engine("pyttsx3", pyttsx3_engine)
        
        # Test auto selection
        auto_engine = create_basic_tts("auto")
        await test_engine("Auto-selected", auto_engine)
        
        print("\n✅ TTS engine testing completed!")
    
    return asyncio.run(run_tests())