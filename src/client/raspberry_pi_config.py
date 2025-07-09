"""
Raspberry Pi Audio Configuration
===============================

Configuration specifically tailored for Raspberry Pi with USB Audio.
This file contains the device indices and settings for your hardware setup.

Hardware detected:
- Input (Microphone): card 1: Audio [USB Audio], device 0
- Output (Speaker): card 1: Audio [USB Audio], device 0 (or card 0 for HDMI)
"""

# Audio Device Configuration
# Run the raspberry_pi_audio_config.py script to determine these values
RASPBERRY_PI_INPUT_DEVICE_INDEX = 1  # Will be determined by the config script
RASPBERRY_PI_USB_OUTPUT_DEVICE_INDEX = 1  # USB Audio output
RASPBERRY_PI_HDMI_OUTPUT_DEVICE_INDEX = 0  # HDMI output
# RASPBERRY_PI_USB_OUTPUT_DEVICE_INDEX = 2  # MacBook Air Speakers (was 1 for Pi USB)
# RASPBERRY_PI_HDMI_OUTPUT_DEVICE_INDEX = 2  # MacBook Air Speakers (was 0 for Pi HDMI)

# Preferred output device (change this based on your preference)
PREFERRED_OUTPUT_DEVICE = "USB"  # "USB" or "HDMI"

def get_raspberry_pi_audio_config():
    """
    Returns audio configuration for Raspberry Pi with fallback options.
    
    Returns:
        dict: Configuration with input and output device indices and fallback settings
    """
    config = {
        "input_device_index": RASPBERRY_PI_INPUT_DEVICE_INDEX,
        "output_device_index": None,
        "sample_rate": 24000,  # Primary: 24kHz (server default)
        "fallback_sample_rates": [16000, 22050, 44100, 48000],  # Fallback options
        "channels": 1,
        "format": "paInt16",
        "auto_detect_rate": True,  # Enable automatic sample rate detection
        "validate_format": True   # Enable audio format validation
    }
    
    # Select output device based on preference
    if PREFERRED_OUTPUT_DEVICE == "USB":
        config["output_device_index"] = RASPBERRY_PI_USB_OUTPUT_DEVICE_INDEX
    elif PREFERRED_OUTPUT_DEVICE == "HDMI":
        config["output_device_index"] = RASPBERRY_PI_HDMI_OUTPUT_DEVICE_INDEX
    
    return config

def get_safe_audio_config():
    """
    Returns a conservative audio configuration that should work on most Raspberry Pi setups.
    Use this if you're having audio issues with the default config.
    """
    config = get_raspberry_pi_audio_config()
    config.update({
        "sample_rate": 16000,  # More conservative 16kHz
        "auto_detect_rate": False,  # Disable auto-detection
        "validate_format": False   # Disable validation for stability
    })
    return config

def update_device_indices(input_idx, usb_output_idx, hdmi_output_idx):
    """
    Update the device indices after running the detection script.
    
    Args:
        input_idx: Input device index for USB Audio microphone
        usb_output_idx: Output device index for USB Audio speakers
        hdmi_output_idx: Output device index for HDMI audio
    """
    global RASPBERRY_PI_INPUT_DEVICE_INDEX, RASPBERRY_PI_USB_OUTPUT_DEVICE_INDEX, RASPBERRY_PI_HDMI_OUTPUT_DEVICE_INDEX
    
    RASPBERRY_PI_INPUT_DEVICE_INDEX = input_idx
    RASPBERRY_PI_USB_OUTPUT_DEVICE_INDEX = usb_output_idx
    RASPBERRY_PI_HDMI_OUTPUT_DEVICE_INDEX = hdmi_output_idx
    
    print(f"Updated device indices:")
    print(f"  Input: {input_idx}")
    print(f"  USB Output: {usb_output_idx}")
    print(f"  HDMI Output: {hdmi_output_idx}")
