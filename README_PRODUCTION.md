# AIRA - AI Voice Assistant

## Production Setup

### Raspberry Pi Client

The main client application is located in `direct_client/direct_client_fixed.py`.

#### Quick Start
```bash
cd /home/carry/aira/direct_client
source ~/.pyenv/versions/realtime/bin/activate
python3 direct_client_fixed.py
```

#### Configuration
- Audio configuration: `direct_client/pi_client_config.py`
- TTS settings: `tts_mode_switcher.py`

### Key Components

1. **Audio Pipeline**
   - USB microphone input (48kHz stereo)
   - Speech-to-text (Whisper, 24kHz)
   - AI response generation (OpenAI GPT)
   - Text-to-speech (OpenAI TTS, 24kHz)
   - USB speaker output (48kHz stereo)

2. **Sample Rate Handling**
   - Automatic conversion between 24kHz (AI services) and 48kHz (USB audio)
   - Fixed stereo audio support

### Audio Issues Fixed
- ✅ Stereo sample calculation corrected
- ✅ USB audio device configuration
- ✅ Sample rate auto-detection
- ✅ ALSA configuration optimized

### System Requirements
- Raspberry Pi with USB audio devices
- Python 3.8+
- OpenAI API key configured
- Virtual environment with required packages

For detailed setup instructions, see the original documentation.
