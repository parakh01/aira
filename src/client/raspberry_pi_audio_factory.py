"""
Raspberry Pi Audio Factory
==========================

Factory functions to easily create AudioCapture and AudioPlayer instances
configured for Raspberry Pi hardware.
"""

import logging
from typing import Optional
from .audio_capture import AudioCapture, AudioCaptureEventHandler
from .audio_playback import AudioPlayer
from .raspberry_pi_config import get_raspberry_pi_audio_config

# Import colored logging
try:
    from ..common.colored_logging import get_colored_logger
except ImportError:
    try:
        from src.common.colored_logging import get_colored_logger
    except ImportError:
        def get_colored_logger(name, level=None):
            return logging.getLogger(name)

logger = get_colored_logger(__name__)

def create_raspberry_pi_audio_capture(
    event_handler: AudioCaptureEventHandler,
    vad_parameters: Optional[dict] = None,
    enable_wave_capture: bool = False,
    keyword_model_file: Optional[str] = None,
    streaming_mode: bool = False,
    enable_echo_cancellation: bool = True,
    echo_cancellation_type: str = "simple",
    **kwargs
) -> AudioCapture:
    """
    Create an AudioCapture instance configured for Raspberry Pi.
    
    Args:
        event_handler: The event handler for audio capture callbacks
        vad_parameters: Voice Activity Detection parameters
        enable_wave_capture: Whether to save audio to wave files
        keyword_model_file: Path to keyword recognition model
        streaming_mode: Whether to use streaming mode
        **kwargs: Additional parameters to override defaults
    
    Returns:
        AudioCapture: Configured instance for Raspberry Pi
    """
    # Get Raspberry Pi configuration
    pi_config = get_raspberry_pi_audio_config()
    
    # Merge with any user overrides
    config = {
        "sample_rate": pi_config["sample_rate"],
        "channels": pi_config["channels"],
        "input_device_index": pi_config["input_device_index"],
        "vad_parameters": vad_parameters,
        "enable_wave_capture": enable_wave_capture,
        "keyword_model_file": keyword_model_file,
        "streaming_mode": streaming_mode,
        "enable_echo_cancellation": enable_echo_cancellation,
        "echo_cancellation_type": echo_cancellation_type,
        **kwargs  # User overrides
    }
    
    logger.info(f"Creating Raspberry Pi AudioCapture with config: {config}")
    
    return AudioCapture(event_handler, **config)

def create_raspberry_pi_audio_player(
    min_buffer_fill: int = 3,
    max_buffer_size: int = 0,
    enable_wave_capture: bool = False,
    output_filename: Optional[str] = None,
    **kwargs
) -> AudioPlayer:
    """
    Create an AudioPlayer instance configured for Raspberry Pi.
    
    Args:
        min_buffer_fill: Minimum buffer fill before starting playback
        max_buffer_size: Maximum buffer size (0 = unlimited)
        enable_wave_capture: Whether to save playback to wave files
        output_filename: Wave file output name
        **kwargs: Additional parameters to override defaults
    
    Returns:
        AudioPlayer: Configured instance for Raspberry Pi
    """
    # Get Raspberry Pi configuration
    pi_config = get_raspberry_pi_audio_config()
    
    # Merge with any user overrides
    config = {
        "min_buffer_fill": min_buffer_fill,
        "max_buffer_size": max_buffer_size,
        "enable_wave_capture": enable_wave_capture,
        "output_filename": output_filename,
        "output_device_index": pi_config["output_device_index"],
        "sample_rate": pi_config["sample_rate"],
        **kwargs  # User overrides
    }
    
    logger.info(f"Creating Raspberry Pi AudioPlayer with config: {config}")
    
    player = AudioPlayer(**config)
    
    # Enable automatic sample rate detection for better compatibility
    player.enable_auto_sample_rate_detection()
    logger.info("🔄 Auto sample rate detection enabled for Raspberry Pi")
    
    return player

def setup_raspberry_pi_audio():
    """
    Interactive setup for Raspberry Pi audio configuration.
    This function helps detect and configure audio devices.
    """
    print("Raspberry Pi Audio Setup")
    print("=" * 40)
    print("This will help you configure audio devices for your Raspberry Pi.")
    print()
    
    try:
        # Import the configuration script
        import subprocess
        import sys
        import os
        
        # Get the path to the config script
        config_script = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 
                                   "raspberry_pi_audio_config.py")
        
        if os.path.exists(config_script):
            print("Running audio device detection...")
            result = subprocess.run([sys.executable, config_script], 
                                  capture_output=True, text=True)
            print(result.stdout)
            if result.stderr:
                print("Errors:", result.stderr)
        else:
            print(f"Configuration script not found at: {config_script}")
            print("Please run raspberry_pi_audio_config.py manually to detect devices.")
            
    except Exception as e:
        logger.error(f"Error during audio setup: {e}")
        print(f"Error: {e}")
        print("Please manually configure device indices in raspberry_pi_config.py")
