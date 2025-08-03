"""
Mac Client Configuration
========================

Configuration for connecting the Mac client to the AI service.
Optimized for Mac audio systems with proper sample rates and channels.
"""

# AI SERVICE CONFIGURATION
# Get your OpenAI API key from https://platform.openai.com/account/api-keys
OPENAI_API_KEY = "sk-XD"  # Replace with your key

# Model Configuration
WHISPER_MODEL = "whisper-1"     # Speech-to-text model
GPT_MODEL = "gpt-4.1-nano-2025-04-14"  # LLM model
TTS_MODEL = "tts-1"             # Text-to-speech model
TTS_VOICE = "nova"              # OpenAI TTS voice
TEMPERATURE = 0.7               # Model creativity (0.0 - 1.0)

# AUDIO CONFIGURATION - Optimized for Mac
SAMPLE_RATE = 44100  # Mac standard audio sample rate (44.1kHz)
INPUT_CHANNELS = 1   # Mono audio for voice input
OUTPUT_CHANNELS = 2  # Stereo output for better audio quality

# MAC AUDIO DEVICE CONFIGURATION
# These will be auto-detected, but you can override if needed
MAC_INPUT_DEVICE_INDEX = None    # Auto-detect built-in microphone
MAC_OUTPUT_DEVICE_INDEX = None   # Auto-detect built-in speakers
MAC_PREFERRED_INPUT = "MacBook Air Microphone"   # Preferred input device name
MAC_PREFERRED_OUTPUT = "MacBook Air Speakers"    # Preferred output device name

# Audio buffer configuration
FRAMES_PER_BUFFER = 1024        # Audio buffer size
AUDIO_FORMAT = "paInt16"        # 16-bit audio format

# SYSTEM PROMPT
SYSTEM_PROMPT = """You are a helpful assistant running on a Mac. Keep your responses concise and natural.
If asked to tell a story, make it brief and engaging."""

# CLIENT IDENTITY
MAC_DEVICE_NAME = "macbook_pro_main"  # Change this to match your device
MAC_USER_ID = "mac_user"
MAC_LOCATION = "office"

def get_ai_service_config():
    """
    Returns the AI service configuration.
    """
    from ai_service_client import AIServiceConfig
    
    return AIServiceConfig(
        openai_api_key=OPENAI_API_KEY,
        whisper_model=WHISPER_MODEL,
        gpt_model=GPT_MODEL,
        tts_model=TTS_MODEL,
        tts_voice=TTS_VOICE,
        temperature=TEMPERATURE,
        system_prompt=SYSTEM_PROMPT
    )

def get_mac_identity():
    """
    Returns the Mac client identity configuration.
    """
    return {
        "device_name": MAC_DEVICE_NAME,
        "user_id": MAC_USER_ID,
        "location": MAC_LOCATION,
        "device_type": "macbook",
        "client_version": "1.0.0"
    }

def get_mac_audio_config():
    """
    Returns audio configuration optimized for Mac systems.
    
    Returns:
        dict: Mac-specific audio configuration
    """
    return {
        "input_device_index": MAC_INPUT_DEVICE_INDEX,
        "output_device_index": MAC_OUTPUT_DEVICE_INDEX,
        "sample_rate": SAMPLE_RATE,
        "input_channels": INPUT_CHANNELS,
        "output_channels": OUTPUT_CHANNELS,
        "format": AUDIO_FORMAT,
        "frames_per_buffer": FRAMES_PER_BUFFER,
        "preferred_input": MAC_PREFERRED_INPUT,
        "preferred_output": MAC_PREFERRED_OUTPUT,
        "fallback_sample_rates": [48000, 44100, 24000, 16000],  # Mac common rates
        "auto_detect_devices": True,  # Enable automatic device detection
        "validate_format": True       # Enable audio format validation
    }

def auto_detect_audio_devices():
    """
    Auto-detect the best audio devices for Mac.
    
    Returns:
        tuple: (input_device_index, output_device_index)
    """
    try:
        import pyaudio
        
        pa = pyaudio.PyAudio()
        input_device = None
        output_device = None
        
        # Find devices
        for i in range(pa.get_device_count()):
            device_info = pa.get_device_info_by_index(i)
            device_name = device_info.get('name', '')
            
            # Look for preferred input device
            if (device_info.get('maxInputChannels', 0) > 0 and 
                MAC_PREFERRED_INPUT.lower() in device_name.lower()):
                input_device = i
                
            # Look for preferred output device
            if (device_info.get('maxOutputChannels', 0) > 0 and 
                MAC_PREFERRED_OUTPUT.lower() in device_name.lower()):
                output_device = i
        
        pa.terminate()
        
        return input_device, output_device
        
    except Exception as e:
        print(f"Warning: Could not auto-detect audio devices: {e}")
        return None, None

def print_mac_connection_info():
    """
    Print Mac client configuration information for debugging.
    """
    print("🍎 Mac Client Configuration:")
    print(f"   Device: {MAC_DEVICE_NAME}")
    print(f"   Location: {MAC_LOCATION}")
    print(f"   Sample Rate: {SAMPLE_RATE}Hz")
    print(f"   Input Channels: {INPUT_CHANNELS}")
    print(f"   Output Channels: {OUTPUT_CHANNELS}")
    print()
    
    # Try to detect audio devices
    input_idx, output_idx = auto_detect_audio_devices()
    if input_idx is not None:
        print(f"   Detected Input Device: Index {input_idx}")
    if output_idx is not None:
        print(f"   Detected Output Device: Index {output_idx}")
    print()
    
    print("🎧 Audio Device Tips:")
    print("   - Run 'python -c \"import pyaudio; pa = pyaudio.PyAudio(); [print(f'{i}: {pa.get_device_info_by_index(i)}') for i in range(pa.get_device_count())]; pa.terminate()\"' to list all devices")
    print("   - Update MAC_PREFERRED_INPUT/OUTPUT if you want to use different devices")
    print("   - Mac typically works best with 44.1kHz sample rate")

if __name__ == "__main__":
    print_mac_connection_info()
