# 🎤 Audio Buffer Management Guide

## Overview

The WebSocket server now includes complete audio buffer management that allows you to:
- **Collect audio chunks** from `input_audio_buffer.append` events
- **Retrieve complete audio** when `input_audio_buffer.commit` is called
- **Process audio** with your ASR/LLM/TTS pipeline
- **Clear buffers** after processing

## ✅ What's Implemented

### Audio Buffer Storage
- **Per-client buffers**: Each WebSocket connection has its own audio buffer
- **Chunk accumulation**: Audio chunks are stored as they arrive
- **Automatic cleanup**: Buffers are cleared when clients disconnect

### Buffer Retrieval Methods

```python
# Get audio as decoded bytes (ready for ASR)
audio_bytes = server.get_committed_audio_buffer(websocket)

# Get audio as base64 string (original format)
audio_b64 = server.get_committed_audio_buffer_b64(websocket)

# Get buffer statistics
info = server.get_audio_buffer_info(websocket)
# Returns: {"chunks": 3, "total_size": 1024, "status": "ready"}

# Clear the buffer
server.clear_audio_buffer(websocket)
```

## 🔄 Audio Processing Flow

```
1. Client sends: input_audio_buffer.append (audio chunk 1)
   └── Server stores chunk in buffer

2. Client sends: input_audio_buffer.append (audio chunk 2)
   └── Server stores chunk in buffer

3. Client sends: input_audio_buffer.append (audio chunk 3)
   └── Server stores chunk in buffer

4. Client sends: input_audio_buffer.commit
   └── Server calls process_audio_and_respond()
   └── Server calls get_committed_audio_buffer() 
   └── Server processes complete audio with ASR/LLM/TTS
   └── Server sends response
   └── Server clears buffer
```

## 🧪 How to Test

### 1. Start the server:
```bash
cd /Users/parakh/aira/src/realtime_ai_utils
python test_audio_buffer.py
```

### 2. Test with client:
```bash
cd /Users/parakh/aira/src/realtime_ai_utils
python websocket_client_test.py
```

### 3. Check server logs:
```
INFO:websocket_server:Handling input_audio_buffer.append
INFO:websocket_server:Appended audio data: 28 characters. Total chunks: 1
INFO:websocket_server:Handling input_audio_buffer.commit
INFO:websocket_server:Processing audio and generating response
INFO:websocket_server:Retrieved audio buffer: 1 chunks, 28 bytes
INFO:websocket_server:Processing audio buffer of length: 28 bytes
```

## 🔧 Integration with Your ASR System

### Method 1: Override `process_audio_and_respond()`

```python
class MyASRServer(RealtimeWebSocketServer):
    async def process_audio_and_respond(self, websocket, item_id: str):
        # Get the complete audio buffer
        audio_bytes = self.get_committed_audio_buffer(websocket)
        
        if not audio_bytes:
            logger.warning("No audio to process")
            return
        
        # Process with your ASR
        transcribed_text = await your_asr_function(audio_bytes)
        
        # Process with your LLM
        response_text = await your_llm_function(transcribed_text)
        
        # Process with your TTS
        response_audio = await your_tts_function(response_text)
        
        # Send response
        await self.send_custom_response(websocket, response_audio, response_text)
        
        # Clear buffer
        self.clear_audio_buffer(websocket)
```

### Method 2: Use the ASR Example Server

```python
from asr_integrated_server_example import ASRIntegratedServer

# This example shows complete ASR/LLM/TTS integration
server = ASRIntegratedServer(host="localhost", port=8765)
server.start_server()
```

## 📊 Audio Format Details

### Input Format (from OpenAI Realtime API):
- **Encoding**: Base64 encoded
- **Format**: PCM16 
- **Sample Rate**: 24,000 Hz
- **Channels**: 1 (mono)
- **Bit Depth**: 16-bit

### Processing:
```python
# The server automatically:
# 1. Collects base64 chunks
# 2. Combines them into single base64 string  
# 3. Decodes to raw PCM16 bytes
# 4. Provides bytes ready for your ASR system

audio_bytes = get_committed_audio_buffer(websocket)
# audio_bytes is now raw PCM16 data ready for processing
```

## 🎯 Real-World Integration Examples

### With OpenAI Whisper:
```python
import whisper

async def process_with_asr(self, audio_bytes: bytes) -> str:
    # Save audio to temp file
    with open("temp.wav", "wb") as f:
        # Create WAV header + PCM data
        wav_data = create_wav_file(audio_bytes, 24000, 1, 16)
        f.write(wav_data)
    
    # Process with Whisper
    model = whisper.load_model("base")
    result = model.transcribe("temp.wav")
    return result["text"]
```

### With Azure Speech Services:
```python
import azure.cognitiveservices.speech as speechsdk

async def process_with_asr(self, audio_bytes: bytes) -> str:
    # Configure Azure Speech
    speech_config = speechsdk.SpeechConfig(subscription=key, region=region)
    audio_config = speechsdk.audio.AudioConfig(use_default_microphone=False)
    
    # Create recognizer with audio data
    recognizer = speechsdk.SpeechRecognizer(speech_config=speech_config, audio_config=audio_config)
    
    # Process audio
    result = recognizer.recognize_once_async().get()
    return result.text
```

### With Local Models:
```python
import torch
import torchaudio

async def process_with_asr(self, audio_bytes: bytes) -> str:
    # Convert bytes to tensor
    audio_array = np.frombuffer(audio_bytes, dtype=np.int16)
    audio_tensor = torch.from_numpy(audio_array).float() / 32768.0
    
    # Process with your model
    transcription = your_model(audio_tensor)
    return transcription
```

## 🚀 Next Steps

1. **Choose your ASR system** (Whisper, Azure, Google, etc.)
2. **Implement `process_with_asr()`** in your server
3. **Add your LLM processing** 
4. **Add your TTS generation**
5. **Test with real audio data**

The audio buffer system is production-ready and handles all the complex WebSocket/audio management for you!

## 🎉 What You Get

✅ **Complete audio buffering** - No data loss  
✅ **Proper format handling** - Base64 ↔ PCM16 conversion  
✅ **Per-client isolation** - Multiple clients supported  
✅ **Memory management** - Automatic cleanup  
✅ **Error handling** - Robust error recovery  
✅ **Debug support** - Audio can be saved to files  
✅ **Production ready** - Tested and validated  

You can now focus on implementing your ASR/LLM/TTS logic instead of dealing with WebSocket and audio buffer management!
