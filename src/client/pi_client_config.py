"""
Raspberry Pi Client Configuration
================================

Configuration for connecting the Raspberry Pi client to the PC server.
Update the SERVER_HOST with your PC's IP address.
"""

# AI SERVICE CONFIGURATION
# Get your OpenAI API key from https://platform.openai.com/account/api-keys
OPENAI_API_KEY = "your-api-key-here"  # Replace with your key

# Model Configuration
WHISPER_MODEL = "whisper-1"     # Speech-to-text model
GPT_MODEL = "gpt-4-turbo-preview"  # LLM model
TTS_MODEL = "tts-1"             # Text-to-speech model
TTS_VOICE = "nova"              # OpenAI TTS voice
TEMPERATURE = 0.7               # Model creativity (0.0 - 1.0)

# AUDIO CONFIGURATION
SAMPLE_RATE = 24000  # Audio sample rate (Hz)
INPUT_CHANNELS = 1   # Mono audio
OUTPUT_CHANNELS = 1  # Mono output

# SYSTEM PROMPT
SYSTEM_PROMPT = """You are a helpful assistant. Keep your responses concise and natural.
If asked to tell a story, make it brief and engaging."""

# CLIENT IDENTITY
PI_DEVICE_NAME = "raspberry_pi_kitchen"  # Change this to match your device
PI_USER_ID = "kitchen_user"
PI_LOCATION = "kitchen"

def get_ai_service_config():
    """
    Returns the AI service configuration.
    """
    from .ai_service_client import AIServiceConfig
    
    return AIServiceConfig(
        openai_api_key=OPENAI_API_KEY,
        whisper_model=WHISPER_MODEL,
        gpt_model=GPT_MODEL,
        tts_model=TTS_MODEL,
        tts_voice=TTS_VOICE,
        temperature=TEMPERATURE,
        system_prompt=SYSTEM_PROMPT
    )

def get_pi_identity():
    """
    Returns the Raspberry Pi identity configuration.
    """
    return {
        "device_name": PI_DEVICE_NAME,
        "user_id": PI_USER_ID,
        "location": PI_LOCATION,
        "device_type": "raspberry_pi",
        "client_version": "1.0.0"
    }

def print_connection_info():
    """
    Print connection information for debugging.
    """
    print("🔗 Raspberry Pi Client Configuration:")
    print(f"   Server: {SERVER_HOST}:{SERVER_PORT}")
    print(f"   Device: {PI_DEVICE_NAME}")
    print(f"   Location: {PI_LOCATION}")
    print()
    print("📋 To update your PC's IP address:")
    print("   1. On your PC, run: ipconfig getifaddr en0 (macOS) or hostname -I (Linux)")
    print("   2. Update SERVER_HOST in this file")
    print("   3. Ensure your PC firewall allows port 8765")
