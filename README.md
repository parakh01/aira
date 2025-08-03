The main branch is old - has components for realtime interaction using server and the client connects to the server using websockets, however, it is slow.
The develop branch has direct_client where the client is calling the api calls directly and managing its own events.


# Aira Real-time AI System

Real-time AI conversation system with voice interaction, supporting client-server architecture with streaming audio processing.

## Quick Start

### Client Setup
```bash
pip install -r requirements_client.txt
python src/main_client.py
```

### Server Setup
```bash
pip install -r requirements_server.txt  
python src/main_server.py
```

## Configuration

### Environment Variables
```bash
# OpenAI (Required)
export OPENAI_API_KEY="your-key"

# Azure OpenAI (Optional)
export AZURE_OPENAI_ENDPOINT="wss://your-service.openai.azure.com/openai/realtime"
export AZURE_OPENAI_API_KEY="your-key"
export AZURE_OPENAI_API_VERSION="2024-10-01-preview"

# Azure Speech (Optional - for keyword recognition)
export AZURE_SPEECH_KEY="your-key"
export AZURE_SPEECH_REGION="your-region"
```

## User Management

### Adding Users
Edit `src/server/user_mapping.py`:
```python
USER_DEVICE_MAPPING = {
    "device_name": UserProfile(
        child_names=["Alice"], 
        child_ages=[8],
        restrictions=["no_scary_content"]
    )
}
```

### Client Identity
Update `src/client/client_identity.py` device name to match your mapping.

## Audio Configuration

### Raspberry Pi
Run setup script:
```bash
python src/client/raspberry_pi_audio_factory.py
```

### Manual Audio Setup
Edit device indices in `src/client/raspberry_pi_config.py`:
```python
RASPBERRY_PI_INPUT_DEVICE_INDEX = 1   # Your microphone
RASPBERRY_PI_USB_OUTPUT_DEVICE_INDEX = 2  # Your speaker
```

## TTS Configuration

### Using Single TTS Module
Edit `src/options/streaming_config.py`:
```python
# Options: "openai", "macos", "synthetic", "auto"
TTS_ENGINE_PREFERENCE = "openai"
TTS_QUALITY_LEVEL = "standard"  # "draft", "standard", "high"
```

### macOS System TTS (Fast)
```python
TTS_ENGINE_PREFERENCE = "macos"
```

### OpenAI TTS (High Quality)
```python
TTS_ENGINE_PREFERENCE = "openai"
TTS_QUALITY_LEVEL = "high"
```

## Streaming Configuration

### Low Latency Mode
```python
# In streaming_config.py
STREAMING_CHUNK_DURATION_MS = 50  # Lower = less latency
ENABLE_PARTIAL_RESPONSES = False  # Disable to avoid interruptions
RESPONSE_DELAY_MS = 1  # Minimal delay
```

### Voice Activity Detection
```python
# VAD sensitivity
STREAMING_MIN_SILENCE_DURATION = 1.5  # Seconds before stopping
VAD_THRESHOLD = 0.6  # 0.0-1.0, higher = more sensitive
```

## Architecture

```
Client (audio capture) → WebSocket → Server (ASR/LLM/TTS) → WebSocket → Client (audio playback)
```

### Components
- **Client**: Audio I/O, VAD, keyword detection, WebSocket client
- **Server**: WebSocket server, ASR (Whisper), LLM (GPT), TTS synthesis
- **Common**: Event definitions, audio utilities, configuration

### Key Files
- `src/main_client.py` - Client entry point
- `src/main_server.py` - Server entry point  
- `src/options/streaming_config.py` - Performance tuning
- `src/server/user_mapping.py` - User profiles & safety
- `src/client/client_identity.py` - Device identification

## Safety & Validation

Input validation is automatically enabled based on user age profiles. Configure restrictions in user mappings:
```python
restrictions=["no_scary_content", "educational_only", "age_appropriate"]
```

## Development

### Dependencies
- **Client**: PyAudio, websocket-client, onnxruntime (VAD), azure-cognitiveservices-speech
- **Server**: websockets, scipy (audio processing)
- **Common**: numpy, openai

### External Tools (Optional)
- **macOS TTS**: Built-in `say` command
- **Audio Conversion**: `ffmpeg` or `sox` for format conversion

## Troubleshooting

### Audio Issues
1. Run `python src/client/raspberry_pi_audio_factory.py` to detect devices
2. Check device indices in `raspberry_pi_config.py`
3. Verify PyAudio installation: `python -c "import pyaudio; print('OK')"`

### Connection Issues  
1. Verify WebSocket server is running on `localhost:8765`
2. Check API keys are set correctly
3. Ensure network connectivity for Azure/OpenAI services

### Performance Issues
1. Reduce `STREAMING_CHUNK_DURATION_MS` for lower latency
2. Use "draft" quality TTS for faster synthesis
3. Disable partial responses to reduce CPU usage

