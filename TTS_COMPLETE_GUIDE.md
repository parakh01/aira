# AIRA TTS Complete Guide

## Quick Commands

### Status & Switching
```bash
# Check current configuration
python tts_mode_switcher.py status

# Switch to non-streaming (high quality)
python tts_mode_switcher.py non-streaming high

# Switch to streaming (low latency)
python tts_mode_switcher.py streaming ultra_low

# Optimize for specific use cases
python tts_mode_switcher.py optimize realtime_conversation
python tts_mode_switcher.py optimize podcast_generation
python tts_mode_switcher.py optimize voice_assistant
python tts_mode_switcher.py optimize live_streaming
```

## Current Configuration (Non-Streaming)
- ✅ **Mode**: Non-streaming TTS (complete audio generation)
- ✅ **Quality**: Standard 
- ✅ **Latency**: 3-8 seconds initial delay, then complete playback
- ✅ **Best for**: Complete audio delivery with good quality

## Mode Comparison

| Mode | Latency | Quality | Network | Memory | Use Case |
|------|---------|---------|---------|---------|----------|
| **Non-Streaming** | 3-8s | Highest | Burst transfer | High buffer | Podcasts, audiobooks |
| **Streaming (Ultra-Low)** | 1-2s | Lower | Steady stream | Low buffer | Real-time chat |
| **Streaming (Balanced)** | 1-3s | Good | Steady stream | Medium buffer | Voice assistants |

## Configuration Methods

### Method 1: Direct Config Edit
Edit `src/options/streaming_config.py`:

```python
# For Non-Streaming (Current)
TTS_STREAMING_MODE = False
TTS_SENTENCE_STREAMING = False  
TTS_QUALITY_LEVEL = "standard"

# For Streaming
TTS_STREAMING_MODE = True
TTS_SENTENCE_STREAMING = True
TTS_QUALITY_LEVEL = "draft"  # or "standard" for better quality
```

### Method 2: Runtime Configuration
```python
from src.options.streaming_config import streaming_config

# Switch to streaming mode
streaming_config.tts_streaming = True
streaming_config.tts_sentence_streaming = True
streaming_config.tts_quality_level = "draft"
```

### Method 3: Per-Client Configuration
```python
def get_client_tts_mode(websocket):
    client_prefs = self.get_client_preferences(websocket)
    
    if client_prefs.get('low_latency_mode', False):
        return {'tts_streaming': True, 'tts_quality': 'draft'}
    else:
        return {'tts_streaming': False, 'tts_quality': 'standard'}
```

## Preset Configurations

### Ultra-Low Latency (Real-time Chat)
```python
TTS_STREAMING_MODE = True
TTS_SENTENCE_STREAMING = True
TTS_CHUNK_SIZE_MS = 75
TTS_QUALITY_LEVEL = "draft"
TTS_ENGINE_PREFERENCE = "openai"
```

### Balanced Streaming (Voice Assistant)
```python
TTS_STREAMING_MODE = True
TTS_SENTENCE_STREAMING = True
TTS_CHUNK_SIZE_MS = 150
TTS_QUALITY_LEVEL = "standard"
```

### High Quality Non-Streaming (Podcast)
```python
TTS_STREAMING_MODE = False
TTS_SENTENCE_STREAMING = False
TTS_QUALITY_LEVEL = "high"
```

## When to Use Each Mode

### Use Non-Streaming When:
- 🎯 Audio quality is priority over speed
- 📱 Simple client applications that prefer complete responses
- 🔄 Batch processing or non-real-time scenarios
- 🎵 Avoiding audio artifacts from chunking
- 📡 Network reliability concerns (fewer round trips)

### Use Streaming When:
- ⚡ Low latency is critical (real-time conversations)
- 🎙️ Interactive voice applications (immediate feedback)
- 📺 Live streaming or real-time scenarios
- 💾 Memory constraints (don't want to buffer complete audio)
- 🔊 Progressive audio playback as it's generated

## Technical Implementation

### Server Behavior
```python
# Server automatically chooses based on configuration
if streaming_config.tts_streaming:
    # Uses streaming TTS (process_with_streaming_tts)
    await self.process_with_streaming_tts(response_text, websocket, response_id, output_item_id, client_prefs)
else:
    # Uses non-streaming TTS (process_with_tts + send_complete_response)
    response_audio_bytes = await self.process_with_tts(response_text, client_preferences=client_prefs)
    await self.send_complete_response(websocket, item_id, transcribed_text, response_text, response_audio_bytes)
```

### Client Behavior
```python
# Client automatically adapts to streaming vs non-streaming
def handle_audio_delta(self, event: ResponseAudioDelta):
    if self._collecting_audio:
        # Non-streaming: collect all chunks for complete playback
        self._collected_audio_data.append(audio_bytes)
    else:
        # Streaming: play audio immediately as received
        self._audio_player.enqueue_audio_data(audio_bytes)
```

## Performance Impact

### Non-Streaming Performance
- **Time to First Audio**: 2-5 seconds (depending on text length)
- **Total Processing Time**: Complete before playback
- **Memory Usage**: Full audio buffer (~307KB for typical response)
- **Network Pattern**: Single large transfer

### Streaming Performance  
- **Time to First Audio**: 0.5-1 seconds
- **Total Processing Time**: Overlapped with playback
- **Memory Usage**: Small rolling buffer
- **Network Pattern**: Continuous small transfers

## Testing & Verification

### Verify Configuration
```bash
cd /Users/parakh/aira
python -c "
from src.options.streaming_config import streaming_config
print(f'🔧 TTS Streaming: {streaming_config.tts_streaming}')
print(f'📦 Sentence Streaming: {streaming_config.tts_sentence_streaming}')
print(f'🎭 Quality Level: {streaming_config.tts_quality_level}')
"
```

### Monitor Server Logs
**Non-streaming mode logs:**
```
🔊 Converting to speech: 'text...'
🔊 Generated X bytes of streaming audio using voice 'nova'
📤 Sending complete response: X bytes audio
```

**Streaming mode logs:**
```
🎵 Starting streaming TTS for: 'text...' with voice 'nova'
🎵 Generating TTS for sentence: 'sentence...'
🔊 Generated streaming audio response
```

### System Status Check
After changing modes:
1. **Start server**: `python src/main_server.py`
2. **Check logs** for TTS mode confirmation
3. **Test with client** to verify audio delivery
4. **Monitor latency** and adjust settings as needed

## Troubleshooting

### Common Issues & Solutions

1. **Changes Not Applied**
   ```bash
   # Restart both client and server
   pkill -f "main_server.py" && pkill -f "main_client.py"
   python src/main_server.py &
   python src/main_client.py
   ```

2. **Audio Quality Degradation in Streaming**
   ```python
   TTS_QUALITY_LEVEL = "standard"  # Better quality streaming
   ```

3. **High Latency in Streaming Mode**
   ```python
   TTS_CHUNK_SIZE_MS = 75  # Smaller chunks
   ```

4. **Network Congestion with Streaming**
   ```python
   TTS_CHUNK_SIZE_MS = 200  # Larger chunks
   ```

## Backup & Restore

### Create Backup
```bash
cp src/options/streaming_config.py src/options/streaming_config.py.backup
```

### Quick Restore
```bash
# From backup
cp src/options/streaming_config.py.backup src/options/streaming_config.py

# From git
git checkout -- src/options/streaming_config.py

# Quick rollback to non-streaming
python -c "
from src.options.streaming_config import streaming_config
streaming_config.tts_streaming = False
streaming_config.tts_sentence_streaming = False  
streaming_config.tts_quality_level = 'standard'
print('✅ Restored non-streaming TTS configuration')
"
```

## Key Files

- **Main Config**: `src/options/streaming_config.py`
- **Mode Switcher**: `tts_mode_switcher.py`
- **Server Logic**: `src/main_server.py`
- **Client Handler**: `src/client/realtime_ai_event_handler.py`

## Summary

The AIRA system seamlessly switches between streaming and non-streaming TTS modes:

✅ **Easy Configuration**: Change parameters in `streaming_config.py`  
✅ **No Code Changes**: Server and client automatically adapt  
✅ **Runtime Switching**: Change modes dynamically  
✅ **Per-Client Control**: Different clients can use different modes  
✅ **Quality Options**: Multiple quality levels for each mode  
✅ **Performance Tuning**: Fine-tune latency vs quality trade-offs  

**Current Status**: Optimized for non-streaming TTS with standard quality. Use the mode switcher utility to easily change configurations based on your specific use case requirements.
