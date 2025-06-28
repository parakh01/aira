# ASR Integration Guide

This guide shows how to integrate the `asr_integrated_server_example.py` (WebSocket server) with `web_socket_manager.py` (client) to create a complete ASR-enabled pipeline.

## Architecture Overview

```
┌─────────────────┐    WebSocket     ┌──────────────────────┐
│                 │◄──────────────►  │                      │
│  Client Side    │                  │    Server Side       │
│                 │                  │                      │
│ ┌─────────────┐ │                  │ ┌──────────────────┐ │
│ │ Application │ │                  │ │ ASR Integrated   │ │
│ └─────────────┘ │                  │ │ Server           │ │
│        │        │                  │ └──────────────────┘ │
│ ┌─────────────┐ │                  │          │           │
│ │ Service     │ │                  │ ┌──────────────────┐ │
│ │ Manager     │ │                  │ │ Audio Processing │ │
│ └─────────────┘ │                  │ │ Pipeline:        │ │
│        │        │                  │ │ • ASR (STT)      │ │
│ ┌─────────────┐ │                  │ │ • LLM            │ │
│ │ WebSocket   │ │                  │ │ • TTS            │ │
│ │ Manager     │ │                  │ └──────────────────┘ │
│ └─────────────┘ │                  │                      │
└─────────────────┘                  └──────────────────────┘
```

## Files Overview

### Server Side
- **`asr_integrated_server_example.py`**: Main WebSocket server with ASR integration
- **`websocket_server.py`**: Base WebSocket server infrastructure

### Client Side
- **`web_socket_manager.py`**: WebSocket client manager (modified for local server support)
- **`realtime_ai_service_manager.py`**: Service layer for managing communications
- **`realtime_ai_options.py`**: Configuration options (enhanced with local server settings)

### Integration Examples
- **`integrated_client_example.py`**: Example client application
- **`integration_demo.py`**: Complete demo showing server and client integration

## Quick Start

### 1. Install Dependencies

```bash
pip install websockets websocket-client wave
```

### 2. Run the Complete Demo

The easiest way to see the integration in action:

```bash
cd /Users/parakh/aira/src/realtime_ai_utils
python integration_demo.py
```

This will:
1. Start the ASR integrated server
2. Give you options for interactive or automated demo
3. Show the complete pipeline in action

### 3. Run Server and Client Separately

**Terminal 1 - Start the Server:**
```bash
python asr_integrated_server_example.py
```

**Terminal 2 - Start the Client:**
```bash
python integrated_client_example.py
```

## Configuration

### Server Configuration

The server runs on `localhost:8765` by default. You can modify this in `asr_integrated_server_example.py`:

```python
server = ASRIntegratedServer(host="localhost", port=8765)
```

### Client Configuration

Configure the client to connect to your local server:

```python
from realtime_ai_options import RealtimeAIOptions

options = RealtimeAIOptions(
    api_key="dummy_key",  # Not needed for local server
    model="gpt-4o-realtime-preview",
    modalities=["text", "audio"],
    instructions="You are a helpful assistant.",
    use_local_server=True,
    local_server_host="localhost",
    local_server_port=8765
)
```

## Key Integration Points

### 1. WebSocket Manager Modifications

The `web_socket_manager.py` now supports connecting to local servers:

```python
# Check if connecting to local ASR integrated server
if hasattr(options, 'use_local_server') and options.use_local_server:
    local_host = getattr(options, 'local_server_host', 'localhost')
    local_port = getattr(options, 'local_server_port', 8765)
    self._url = f"ws://{local_host}:{local_port}"
    self._headers = {}  # No auth headers needed for local server
```

### 2. Audio Processing Pipeline

The server processes audio through this pipeline:

1. **Audio Input**: Client sends audio data via WebSocket
2. **ASR Processing**: `process_with_asr()` - Convert speech to text
3. **LLM Processing**: `process_with_llm()` - Generate response text
4. **TTS Processing**: `process_with_tts()` - Convert text to speech
5. **Audio Response**: Send processed audio back to client

### 3. Event Flow

**Client → Server:**
```
input_audio_buffer.append → input_audio_buffer.commit → conversation.item.create → response.create
```

**Server → Client:**
```
response.created → response.audio.delta → response.audio.transcript.delta → response.done
```

## Customization

### Implementing Real ASR/LLM/TTS

Replace the mock implementations in `asr_integrated_server_example.py`:

```python
async def process_with_asr(self, audio_bytes: bytes) -> str:
    # Replace with your ASR implementation:
    # - OpenAI Whisper
    # - Google Speech-to-Text
    # - Azure Speech Services
    pass

async def process_with_llm(self, text: str) -> str:
    # Replace with your LLM implementation:
    # - OpenAI GPT
    # - Anthropic Claude
    # - Local models
    pass

async def process_with_tts(self, text: str) -> bytes:
    # Replace with your TTS implementation:
    # - OpenAI TTS
    # - ElevenLabs
    # - Azure Speech Services
    pass
```

### Adding Custom Event Handlers

You can extend the server to handle additional events:

```python
class CustomASRServer(ASRIntegratedServer):
    async def handle_custom_event(self, websocket, event_data):
        # Your custom event handling logic
        pass
```

## Debugging

### Audio Debug Files

The server saves debug audio files as `debug_audio_<item_id>.wav` to help you:
- Verify audio is being received correctly
- Debug audio format issues
- Test your ASR implementation with real audio

### Logging

Enable detailed logging:

```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

## Example Use Cases

### 1. Voice Assistant

```python
# Client sends voice command
client.send_audio_file("voice_command.wav")

# Server processes: Voice → Text → LLM → TTS → Voice Response
# Client receives audio response
```

### 2. Real-time Conversation

```python
# Start audio streaming (future implementation)
client.start_audio_streaming()

# Continuous audio processing with voice activity detection
# Real-time responses with minimal latency
```

### 3. Multi-modal Interaction

```python
# Send text message
client.send_text_message("Hello, how are you?")

# Send audio file
client.send_audio_file("question.wav")

# Server processes both and responds appropriately
```

## Troubleshooting

### Connection Issues

1. **Server not starting**: Check if port 8765 is available
2. **Client can't connect**: Ensure server is running first
3. **WebSocket errors**: Check firewall settings

### Audio Issues

1. **No audio processing**: Check audio file format (should be PCM 16-bit, 24kHz)
2. **Empty audio buffer**: Ensure audio data is being sent correctly
3. **TTS not working**: Verify TTS implementation returns proper audio format

### Integration Issues

1. **Import errors**: Ensure all files are in the same directory
2. **Event format mismatches**: Check OpenAI Realtime API documentation
3. **Async/sync issues**: Server uses async, client uses sync threading

## Next Steps

1. **Implement Real Services**: Replace mock ASR/LLM/TTS with actual services
2. **Add Voice Activity Detection**: Implement real-time audio streaming
3. **Enhance Error Handling**: Add robust error recovery and reconnection
4. **Performance Optimization**: Optimize for low-latency real-time processing
5. **Security**: Add authentication and input validation for production use

## Support

For issues or questions:
1. Check the debug audio files to verify audio processing
2. Enable debug logging to see detailed event flow
3. Review the OpenAI Realtime API documentation for event formats
4. Test with the provided demo scripts first
