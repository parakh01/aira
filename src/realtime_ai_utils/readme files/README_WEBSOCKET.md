# Realtime AI WebSocket Server

This directory contains a WebSocket server that implements the OpenAI Realtime API protocol, allowing you to create your own realtime AI service that's compatible with OpenAI's Realtime API clients.

## Overview

The WebSocket server (`websocket_server.py`) handles all the standard OpenAI Realtime API events and provides integration points where you can add your own ASR (Automatic Speech Recognition), LLM (Large Language Model), and TTS (Text-to-Speech) processing logic.

## Files

- `websocket_server.py` - Main WebSocket server implementing OpenAI Realtime API
- `web_socket_manager.py` - Client-side WebSocket manager for connecting to servers
- `websocket_client_test.py` - Test client for validating server functionality
- `demo_integrated_server.py` - Example showing how to integrate with existing components
- `requirements_websocket.txt` - Python dependencies needed for WebSocket functionality

## Features

### Supported Events

The server handles all major OpenAI Realtime API events:

**Session Management:**
- `session.update` → `session.updated`
- `session.created` (sent automatically on connection)

**Audio Buffer Management:**
- `input_audio_buffer.append` 
- `input_audio_buffer.commit` → `input_audio_buffer.committed`
- `input_audio_buffer.clear` → `input_audio_buffer.cleared`

**Conversation Management:**
- `conversation.item.create` → `conversation.item.created`
- `conversation.item.truncate` → `conversation.item.truncated`
- `conversation.item.delete` → `conversation.item.deleted`

**Response Generation:**
- `response.create` → `response.created`, `response.audio.delta`, `response.done`
- `response.cancel` → `response.cancelled`

### Integration Points

The server provides clear integration points where you can add your processing logic:

1. **ASR Integration** - In `handle_audio_buffer_commit()` and `process_audio_and_respond()`
2. **LLM Integration** - In `generate_response()` and `process_audio_and_respond()`
3. **TTS Integration** - In `send_mock_audio_response()` and response generation

## Installation

1. Install required dependencies:
```bash
pip install -r requirements_websocket.txt
```

2. Import the server in your code:
```python
from realtime_ai_utils import RealtimeWebSocketServer
```

## Usage

### Basic Server Setup

```python
from realtime_ai_utils import RealtimeWebSocketServer
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)

# Create and start server
server = RealtimeWebSocketServer(host="localhost", port=8765)
server.start_server()

# Keep server running
try:
    import time
    while True:
        time.sleep(1)
except KeyboardInterrupt:
    server.stop_server()
```

### Integration with Existing Components

```python
from realtime_ai_utils import (
    RealtimeWebSocketServer,
    RealtimeAIOptions,
    RealtimeAIServiceManager
)

# Setup your existing components
options = RealtimeAIOptions(
    api_key="your-api-key",
    model="gpt-4o-realtime-preview",
    modalities=["text", "audio"],
    instructions="You are a helpful assistant."
)

service_manager = RealtimeAIServiceManager()

# Create server
server = RealtimeWebSocketServer()
server.start_server()
```

### Testing the Server

1. Start the server:
```bash
python demo_integrated_server.py
```

2. In another terminal, run the test client:
```bash
python websocket_client_test.py
```

## Customization

### Adding Your ASR Logic

Modify the `process_audio_and_respond()` method in `websocket_server.py`:

```python
async def process_audio_and_respond(self, websocket, item_id: str):
    # TODO: Add your ASR logic here
    # audio_data = get_committed_audio_buffer()
    # text = your_asr_function(audio_data)
    
    # TODO: Add your LLM logic here
    # response_text = your_llm_function(text)
    
    # TODO: Add your TTS logic here
    # audio_response = your_tts_function(response_text)
    
    # Send the response using the existing event flow
    await self.send_response_with_audio(websocket, audio_response)
```

### Adding Your LLM Logic

Modify the `generate_response()` method:

```python
async def generate_response(self, websocket, response_id: str):
    # TODO: Call your LLM here
    # response_text = your_llm_function(conversation_context)
    
    # TODO: Convert to audio if needed
    # audio_data = your_tts_function(response_text)
    
    # Send using existing event structure
    await self.send_audio_response(websocket, response_id, audio_data)
```

### Adding Your TTS Logic

Modify the `send_mock_audio_response()` method to use real TTS:

```python
async def send_mock_audio_response(self, websocket, response_id: str, item_id: str):
    # TODO: Replace with your TTS logic
    # audio_chunks = your_tts_function_streaming(text)
    
    for chunk in audio_chunks:
        # Send real audio delta
        await self.send_event(websocket, {
            "event_id": self.generate_event_id(),
            "type": "response.audio.delta",
            "response_id": response_id,
            "item_id": item_id,
            "output_index": 0,
            "content_index": 0,
            "delta": base64.b64encode(chunk).decode()
        })
```

## Event Flow

1. **Client connects** → Server sends `session.created`
2. **Client sends audio** → `input_audio_buffer.append`
3. **Client commits audio** → Server processes with ASR → LLM → TTS
4. **Server responds** → `response.created` → `response.audio.delta` → `response.done`

## Protocol Compliance

The server implements the OpenAI Realtime API protocol as documented at:
https://platform.openai.com/docs/api-reference/realtime-server-events

This means any client that works with OpenAI's Realtime API should work with this server once you implement your processing logic.

## Development Notes

- The server currently returns mock responses - you need to implement your ASR/LLM/TTS logic
- All WebSocket communication is JSON-based following OpenAI's format
- Audio data should be base64-encoded PCM16 format
- The server supports both text and audio modalities
- Error handling follows OpenAI's error event format

## Next Steps

1. Implement your ASR logic in the audio processing methods
2. Integrate your LLM for response generation
3. Add your TTS for audio response synthesis
4. Test with real audio data
5. Deploy and scale as needed
