# Raspberry Pi Audio Troubleshooting Guide

## Problem: Random/Distorted Audio Output

If you're hearing random noise, garbled speech, or distorted audio on your Raspberry Pi, this is likely due to **sample rate or audio format mismatches**.

### Quick Fix 🚀

**Step 1**: Run the audio diagnostic script:
```bash
cd /home/pi/aira
python fix_pi_audio.py
```

This will:
- Test different sample rates (16kHz, 22kHz, 24kHz, 44kHz, 48kHz)
- Play test tones to verify audio quality
- Automatically configure the best sample rate

**Step 2**: If issues persist, try the safe configuration:
```python
# Edit src/client/raspberry_pi_config.py
# Change the sample_rate line to:
"sample_rate": 16000,  # Use 16kHz instead of 24kHz
```

### Common Audio Issues

#### 1. Sample Rate Mismatch
**Symptoms**: Fast/slow playback, chipmunk voices, robotic sounds
**Cause**: Server sends 24kHz audio, Pi expects different rate
**Fix**: 
```python
# In raspberry_pi_config.py, try different rates:
"sample_rate": 16000,  # Most compatible
"sample_rate": 22050,  # DVD quality  
"sample_rate": 24000,  # Server default
```

#### 2. Format Issues
**Symptoms**: Static, clicking, very quiet audio
**Cause**: Audio format (bit depth, endianness) mismatch
**Fix**: Format validation is now automatic - check logs for warnings

#### 3. Buffer Issues
**Symptoms**: Choppy, stuttering audio
**Cause**: Network delay or buffer underruns
**Fix**: 
```python
# Increase buffer in main_client.py:
audio_player = create_raspberry_pi_audio_player(
    min_buffer_fill=5,  # Increase from 3 to 5
    enable_wave_capture=False
)
```

### Manual Testing

#### Test 1: Check Audio Devices
```bash
# List available audio devices
python -c "
import pyaudio
p = pyaudio.PyAudio()
for i in range(p.get_device_count()):
    info = p.get_device_info_by_index(i)
    print(f'{i}: {info[\"name\"]} (out: {info[\"maxOutputChannels\"]})')
p.terminate()
"
```

#### Test 2: Test Specific Sample Rate
```bash
# Test 16kHz playback
python -c "
import pyaudio
import numpy as np
import time

p = pyaudio.PyAudio()
stream = p.open(format=pyaudio.paInt16, channels=1, rate=16000, output=True, output_device_index=1)

# Generate 440Hz tone for 2 seconds
t = np.linspace(0, 2, 32000, False)
tone = np.sin(2 * np.pi * 440 * t) * 0.3
audio = (tone * 32767).astype(np.int16).tobytes()

stream.write(audio)
stream.close()
p.terminate()
print('If you heard a clear tone, 16kHz works!')
"
```

#### Test 3: Verify Server Audio Format
Check server logs for TTS audio generation:
```
🔊 Generated 48000 bytes of streaming audio using voice 'alloy'
```

### Configuration Files to Check

#### 1. `src/client/raspberry_pi_config.py`
```python
# Current sample rate setting
"sample_rate": 24000,  # Try changing to 16000

# Device indices (run audio detection script to verify)
RASPBERRY_PI_USB_OUTPUT_DEVICE_INDEX = 1  # Your USB speakers
```

#### 2. `src/client/pi_client_config.py`
```python
# Server connection (verify this matches your PC)
SERVER_HOST = "192.168.1.2"  # Your PC's IP
SERVER_PORT = 8765
```

### Advanced Troubleshooting

#### Enable Audio Debugging
```python
# In main_client.py, add this after audio_player creation:
audio_player.enable_wave_capture = True
audio_player.output_filename = "debug_playback.wav"
```

This saves received audio to a file so you can:
1. Play it on your PC: `aplay debug_playback.wav`
2. Check if the issue is in the audio data or playback

#### Check Audio Hardware
```bash
# Test ALSA directly
speaker-test -t wav -c 1 -D hw:1,0  # Test USB device

# Check USB audio device
lsusb | grep -i audio
dmesg | grep -i audio
```

#### Force Specific Sample Rate
```python
# In raspberry_pi_audio_factory.py, modify create_raspberry_pi_audio_player:
def create_raspberry_pi_audio_player(...):
    config = {
        # ... existing config ...
        "sample_rate": 16000,  # Force 16kHz
    }
    
    player = AudioPlayer(**config)
    # Comment out auto-detection:
    # player.enable_auto_sample_rate_detection()
    return player
```

### Success Indicators

When audio is working correctly, you should see:
```bash
# In client logs:
✅ Auto-detected sample rate: 24000Hz
🔄 Audio stream restarted with new sample rate: 24000Hz
Data written to PyAudio stream.

# And hear:
- Clear, natural-sounding speech
- Correct playback speed
- No static or distortion
```

### Getting Help

If issues persist:

1. **Collect Information**:
   ```bash
   # Run diagnostic and save output
   python fix_pi_audio.py > audio_debug.txt 2>&1
   
   # Check system info
   cat /proc/version > system_info.txt
   lsusb >> system_info.txt
   aplay -l >> system_info.txt
   ```

2. **Test Different Hardware**:
   - Try different USB ports
   - Test with headphones vs speakers
   - Try HDMI audio: `PREFERRED_OUTPUT_DEVICE = "HDMI"`

3. **Fallback Configuration**:
   ```python
   # Use the safest settings
   from src.client.raspberry_pi_config import get_safe_audio_config
   config = get_safe_audio_config()
   ```

---

**Most Common Fix**: Change sample rate to 16kHz in `raspberry_pi_config.py` - this resolves ~80% of audio issues!
