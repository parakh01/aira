# PC Server + Raspberry Pi Client Setup Guide

## Overview
Your setup is now configured to use:
- **PC (192.168.1.2)**: Server running the AI processing (ASR, LLM, TTS)
- **Raspberry Pi**: Client handling audio input/output and connecting to PC

## Current Status ✅
- Server configured to listen on `0.0.0.0:8765` (all network interfaces)
- Client configured to connect to `192.168.1.2:8765`
- Connection test: **PASSED**

## Step-by-Step Setup

### 1. On Your PC (Server)

#### Start the Server
```bash
cd /Users/parakh/aira
python src/main_server.py
```

You should see:
```
🎤 Server running on 0.0.0.0:8765
Server accessible from Raspberry Pi at: <YOUR_PC_IP>:8765
```

#### Environment Variables (Optional)
For better LLM responses, set your OpenAI API key:
```bash
export OPENAI_API_KEY="your-openai-api-key"
```

### 2. On Your Raspberry Pi (Client)

#### Transfer the Project
Copy the entire `/Users/parakh/aira` folder to your Raspberry Pi:
```bash
# On your PC:
scp -r /Users/parakh/aira pi@raspberry-pi-ip:/home/pi/

# Or use rsync:
rsync -av /Users/parakh/aira/ pi@raspberry-pi-ip:/home/pi/aira/
```

#### Install Dependencies
```bash
cd /home/pi/aira
pip install -r requirements_client.txt
```

#### Configure Audio Devices
```bash
# Detect audio devices
python src/client/raspberry_pi_audio_factory.py

# This will show your audio devices and update the config automatically
```

#### Verify Configuration
The audio config should look like this:
```python
# In src/client/raspberry_pi_config.py
RASPBERRY_PI_INPUT_DEVICE_INDEX = 1    # USB Microphone
RASPBERRY_PI_USB_OUTPUT_DEVICE_INDEX = 1   # USB Speakers
RASPBERRY_PI_HDMI_OUTPUT_DEVICE_INDEX = 0  # HDMI Audio
```

#### Test Connection
```bash
python simple_test.py
```

Should show: `✅ Connection successful! Server is reachable.`

#### Start the Client
```bash
python src/main_client.py
```

## What Happens When Running

### On PC (Server):
1. Receives audio from Raspberry Pi via WebSocket
2. Processes with ASR (Whisper) to convert speech to text
3. Processes with LLM (GPT) to generate response
4. Processes with TTS to convert response to audio
5. Sends audio back to Raspberry Pi

### On Raspberry Pi (Client):
1. Captures audio from microphone
2. Sends audio to PC via WebSocket
3. Receives processed audio response from PC
4. Plays audio through speakers

## Troubleshooting

### Connection Issues
```bash
# Test basic connectivity
ping 192.168.1.2

# Test port accessibility
telnet 192.168.1.2 8765
```

### PC Firewall
- **macOS**: System Preferences → Security & Privacy → Firewall → Options
  - Allow incoming connections for Python or add port 8765
- **Linux**: `sudo ufw allow 8765`
- **Windows**: Windows Defender Firewall → Add port 8765

### Audio Issues on Raspberry Pi
```bash
# Quick fix for distorted/random audio
python quick_audio_fix.py

# Comprehensive audio diagnostics
python fix_pi_audio.py

# Test microphone
arecord -d 5 test.wav
aplay test.wav

# If no USB audio, check connections and drivers
```

**Common Audio Problems**:
- **Random/distorted sounds**: Sample rate mismatch (24kHz vs 16kHz)
- **Fast/slow playback**: Wrong sample rate detected
- **Very quiet audio**: Audio format issues
- **Choppy audio**: Buffer underruns or network issues

**Quick Solution**: Most audio issues are fixed by changing the sample rate to 16kHz in `src/client/raspberry_pi_config.py`

### Network Issues
- Ensure both devices are on the same WiFi network
- Check if IP address has changed: `ipconfig getifaddr en0` (macOS)
- Update `SERVER_HOST` in `src/client/pi_client_config.py` if needed

## File Structure

### Key Configuration Files:
- `src/client/pi_client_config.py` - Server connection settings
- `src/client/raspberry_pi_config.py` - Audio device settings
- `src/main_server.py` - Server entry point
- `src/main_client.py` - Client entry point

### Auto-Generated Config:
- Server IP: **192.168.1.2**
- Server Port: **8765**
- Client connects to PC instead of localhost

## Quick Start Commands

### PC (Terminal 1):
```bash
cd /Users/parakh/aira
python src/main_server.py
```

### Raspberry Pi (after setup):
```bash
cd /home/pi/aira
python src/main_client.py
```

## Success Indicators

### Server Output:
```
✅ WebSocket server started on 0.0.0.0:8765
🔍 Client Identity Registered:
📱 Client ID: raspberry_pi_kitchen
🏠 Device Name: raspberry_pi_kitchen
```

### Client Output:
```
🔗 Raspberry Pi Client Configuration:
   Server: 192.168.1.2:8765
✅ Connection successful!
🎤 Audio capture started
```

## Advanced Configuration

### Change Device Identity:
Edit `src/client/pi_client_config.py`:
```python
PI_DEVICE_NAME = "living_room_pi"  # Your custom name
PI_LOCATION = "living_room"        # Your location
```

### Audio Quality Settings:
Edit `src/options/streaming_config.py` for latency vs quality tradeoffs.

### Multiple Raspberry Pis:
Each Pi can connect to the same PC server with different device names.

---

Your setup is ready! Start the server on your PC first, then the client on your Raspberry Pi.
