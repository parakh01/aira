"""
Echo Cancellation Configuration
==============================

Configuration settings for echo cancellation to eliminate audio feedback loops.
"""

# Echo cancellation settings
ECHO_CANCELLATION_ENABLED = True
ECHO_CANCELLATION_TYPE = "simple"  # "simple" or "adaptive"

# Simple echo cancellation parameters
ECHO_BUFFER_DURATION_MS = 500  # Duration of reference audio buffer
ECHO_FADE_DURATION_MS = 50     # Fade in/out duration when muting
ECHO_MUTE_DELAY_MS = 100       # Additional mute time after output stops
ECHO_ATTENUATION_FACTOR = 0.05 # How much to attenuate input during output (0.0-1.0)

# Adaptive echo cancellation parameters (if using adaptive type)
ECHO_FILTER_LENGTH = 512       # Length of adaptive filter
ECHO_STEP_SIZE = 0.01         # Learning rate for adaptive algorithm

# Voice Activity Detection integration
ECHO_VAD_INTEGRATION = True    # Whether to integrate with VAD for smarter muting
ECHO_VAD_THRESHOLD = 0.3      # VAD threshold during echo cancellation

# Audio device specific settings
ECHO_INPUT_DEVICE_ISOLATION = False   # Whether input device is isolated from output
ECHO_HARDWARE_ECHO_CANCELLATION = False  # Whether hardware provides echo cancellation

# Debug and logging
ECHO_DEBUG_LOGGING = False     # Enable detailed echo cancellation logging
ECHO_SAVE_DEBUG_AUDIO = False  # Save processed audio for debugging

def get_echo_cancellation_config():
    """
    Returns the current echo cancellation configuration.
    
    Returns:
        dict: Echo cancellation configuration parameters
    """
    return {
        "enabled": ECHO_CANCELLATION_ENABLED,
        "type": ECHO_CANCELLATION_TYPE,
        "buffer_duration_ms": ECHO_BUFFER_DURATION_MS,
        "fade_duration_ms": ECHO_FADE_DURATION_MS,
        "mute_delay_ms": ECHO_MUTE_DELAY_MS,
        "attenuation_factor": ECHO_ATTENUATION_FACTOR,
        "filter_length": ECHO_FILTER_LENGTH,
        "step_size": ECHO_STEP_SIZE,
        "vad_integration": ECHO_VAD_INTEGRATION,
        "vad_threshold": ECHO_VAD_THRESHOLD,
        "input_device_isolation": ECHO_INPUT_DEVICE_ISOLATION,
        "hardware_echo_cancellation": ECHO_HARDWARE_ECHO_CANCELLATION,
        "debug_logging": ECHO_DEBUG_LOGGING,
        "save_debug_audio": ECHO_SAVE_DEBUG_AUDIO
    }

def create_echo_cancellation_parameters(sample_rate: int = 24000):
    """
    Create echo cancellation parameters based on configuration and sample rate.
    
    Args:
        sample_rate: Audio sample rate in Hz
        
    Returns:
        dict: Parameters for echo cancellation initialization
    """
    config = get_echo_cancellation_config()
    
    return {
        "cancellation_type": config["type"],
        "sample_rate": sample_rate,
        "buffer_duration_ms": config["buffer_duration_ms"],
        "fade_duration_ms": config["fade_duration_ms"],
        "mute_delay_ms": config["mute_delay_ms"],
        "attenuation_factor": config["attenuation_factor"]
    }
