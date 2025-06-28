# Streaming Speech-to-Text System

A complete real-time speech recognition system with Voice Activity Detection (VAD), wake word detection, and Automatic Speech Recognition (ASR).

## Features

### 1. Voice Activity Detection (VAD)
- Uses WebRTC VAD for real-time speech detection
- Configurable aggressiveness levels (0-3)
- Efficient frame-by-frame processing
- Handles background noise filtering

### 2. Wake Word Detection
- Continuous monitoring for configurable wake words
- Uses Google Speech Recognition API
- Supports custom wake words (default: "hey aira")
- Low latency detection

### 3. Automatic Speech Recognition (ASR)
- Full speech transcription after wake word detection
- Google Speech Recognition API integration
- Automatic silence detection for speech endpoints
- Audio file saving for debugging

### 4. Real-time Processing
- Threaded architecture for smooth operation
- Queue-based audio handling
- Non-blocking audio processing
- Configurable buffer management

## Installation

### Prerequisites
```bash
pip install sounddevice numpy webrtcvad scipy SpeechRecognition
```

### System Requirements
- Python 3.7+
- Internet connection (for Google Speech Recognition)
- Microphone access permissions
- macOS/Linux/Windows compatibility

## Usage

### Basic Usage
```python
from demo_stt_system import StreamingSpeechToText

# Create system with default settings
stt = StreamingSpeechToText()

# Start listening
stt.start_listening()
```

### Custom Configuration
```python
# Custom wake word and sample rate
stt = StreamingSpeechToText(
    wake_word="computer",
    sample_rate=16000
)

# Start listening
stt.start_listening()
```

## Available Scripts

### 1. `demo_stt_system.py`
Complete demonstration system with all features:
```bash
python3 demo_stt_system.py
```

### 2. `quick_test.py`
Quick test with simplified setup:
```bash
python3 quick_test.py
```

### 3. `test_audio.py`
Test audio input and VAD functionality:
```bash
python3 test_audio.py
```

### 4. `test_streaming.py`
Lightweight streaming test without full ASR:
```bash
python3 test_streaming.py
```

## How It Works

### Workflow
1. **Audio Capture**: Continuous audio input via sounddevice
2. **VAD Processing**: WebRTC VAD detects speech activity
3. **Wake Word Detection**: Google Speech Recognition monitors for wake word
4. **Speech Recording**: Records audio after wake word detection
5. **Silence Detection**: Automatically detects end of speech
6. **Transcription**: Full speech recognition on recorded audio
7. **Output**: Returns transcribed text

### Architecture
```
Audio Input → VAD → Wake Word Detection → Speech Recording → ASR → Text Output
                ↓
           Audio Queue → Processing Thread → Buffer Management
```

## Configuration Options

### Audio Parameters
- `sample_rate`: Audio sample rate (default: 16000 Hz)
- `frame_duration`: Processing frame duration (default: 30ms)

### VAD Settings
- `vad_aggressiveness`: WebRTC VAD aggressiveness (0-3, default: 1)

### Wake Word Settings
- `wake_word`: Custom wake word phrase (default: "hey aira")

### Speech Processing
- `max_silence_frames`: Frames of silence to end speech (default: 30)
- `buffer_size`: Audio buffer size for wake word detection

## API Reference

### StreamingSpeechToText Class

#### Methods

**`__init__(wake_word="hey aira", sample_rate=16000)`**
- Initialize the speech-to-text system
- `wake_word`: Wake word phrase to listen for
- `sample_rate`: Audio sample rate in Hz

**`start_listening()`**
- Start the streaming speech recognition
- Blocks until stopped with Ctrl+C

**`stop_listening()`**
- Stop the streaming system and print statistics

**`process_recorded_speech()`**
- Process and transcribe recorded speech
- Returns transcribed text or None

#### Properties

**`stats`**
- Dictionary containing usage statistics:
  - `wake_word_detections`: Number of wake words detected
  - `speech_recordings`: Number of speech recordings
  - `transcriptions`: Successful transcriptions
  - `errors`: Number of errors encountered

## Troubleshooting

### Common Issues

**1. No audio input detected**
- Check microphone permissions
- Verify microphone is connected and working
- Test with `python3 test_audio.py`

**2. Wake word not detected**
- Speak clearly and loudly
- Check internet connection
- Try simpler wake words like "hello"

**3. Poor transcription quality**
- Reduce background noise
- Speak closer to microphone
- Check audio levels with test scripts

**4. High CPU usage**
- Reduce VAD aggressiveness
- Increase frame duration
- Check for audio device issues

### Error Messages

**"VAD Error"**
- Audio frame size mismatch
- Check sample rate settings
- Verify audio device compatibility

**"Google Speech Recognition service error"**
- Internet connection issues
- API rate limiting
- Service temporarily unavailable

## Performance Tips

### Optimization
1. **Reduce VAD aggressiveness** for noisy environments
2. **Increase buffer sizes** for slower systems
3. **Use smaller frame durations** for faster response
4. **Monitor statistics** to identify bottlenecks

### Resource Usage
- **CPU**: ~5-15% on modern systems
- **Memory**: ~50-100MB typical usage
- **Network**: Minimal (only for transcription)

## Examples

### Example 1: Simple Wake Word System
```python
# Create system
stt = StreamingSpeechToText(wake_word="jarvis")

# Start listening
print("Say 'jarvis' followed by your command...")
stt.start_listening()
```

### Example 2: Custom Processing
```python
class CustomSTT(StreamingSpeechToText):
    def process_recorded_speech(self):
        # Custom processing logic
        transcription = super().process_recorded_speech()
        if transcription:
            # Send to your API, save to file, etc.
            self.handle_command(transcription)
        return transcription
    
    def handle_command(self, text):
        print(f"Processing command: {text}")
        # Your custom logic here
```

### Example 3: Statistics Monitoring
```python
stt = StreamingSpeechToText()

try:
    stt.start_listening()
except KeyboardInterrupt:
    # Print final statistics
    stt.print_stats()
```

## Dependencies

- **sounddevice**: Audio input/output
- **numpy**: Numerical processing
- **webrtcvad**: Voice Activity Detection
- **scipy**: Audio file handling
- **SpeechRecognition**: Google Speech Recognition API

## License

This implementation is for educational and development purposes. Ensure compliance with Google Speech Recognition API terms of service for production use.

## Support

For issues or questions:
1. Check the troubleshooting section
2. Run test scripts to isolate problems
3. Verify all dependencies are installed correctly
4. Check microphone permissions and audio settings
