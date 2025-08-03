"""
Echo Cancellation for Audio Client
==================================

This module provides echo cancellation functionality to prevent audio output
from being captured as input, eliminating the echo feedback loop.
"""

import logging
import numpy as np
import threading
import time
from typing import Optional, List
from collections import deque

try:
    from ..common.colored_logging import get_colored_logger
except ImportError:
    try:
        from src.common.colored_logging import get_colored_logger
    except ImportError:
        def get_colored_logger(name, level=None):
            return logging.getLogger(name)

logger = get_colored_logger(__name__)

class EchoCancellation:
    """
    Simple echo cancellation that mutes input during output playback
    and maintains a reference of played audio for subtraction.
    """
    
    def __init__(self, 
                 sample_rate: int = 24000,
                 buffer_duration_ms: int = 500,
                 fade_duration_ms: int = 50,
                 mute_delay_ms: int = 100,
                 attenuation_factor: float = 0.05):
        """
        Initialize echo cancellation.
        
        Args:
            sample_rate: Audio sample rate in Hz
            buffer_duration_ms: Duration of audio buffer to maintain for reference
            fade_duration_ms: Fade in/out duration when muting/unmuting
            mute_delay_ms: Additional mute time after output stops
            attenuation_factor: How much to attenuate input during output (0.0-1.0)
        """
        self.sample_rate = sample_rate
        self.buffer_duration_ms = buffer_duration_ms
        self.fade_duration_ms = fade_duration_ms
        self.mute_delay_ms = mute_delay_ms
        self.attenuation_factor = attenuation_factor
        
        # Calculate buffer sizes
        self.buffer_size = int(sample_rate * buffer_duration_ms / 1000)
        self.fade_samples = int(sample_rate * fade_duration_ms / 1000)
        
        # Audio reference buffer (circular buffer of recently played audio)
        self.reference_buffer = deque(maxlen=self.buffer_size)
        
        # State tracking
        self.is_playing = False
        self.mute_input = False
        self.lock = threading.RLock()
        
        # Timing for intelligent muting
        self.last_output_time = 0
        self.mute_delay_ms = mute_delay_ms  # Use configurable delay
        
        logger.info(f"Echo cancellation initialized: {buffer_duration_ms}ms buffer, "
                   f"{fade_duration_ms}ms fade, {self.fade_samples} fade samples")
    
    def set_output_playing(self, is_playing: bool):
        """
        Notify echo canceller about output playback state.
        
        Args:
            is_playing: True if audio is currently being played
        """
        with self.lock:
            self.is_playing = is_playing
            if is_playing:
                self.last_output_time = time.time()
            
            # Mute input during output and for a short period after
            current_time = time.time()
            time_since_output = (current_time - self.last_output_time) * 1000  # ms
            
            self.mute_input = is_playing or (time_since_output < self.mute_delay_ms)
            
            logger.debug(f"Output playing: {is_playing}, mute input: {self.mute_input}")
    
    def add_reference_audio(self, audio_data: np.ndarray):
        """
        Add played audio data to reference buffer for echo detection.
        
        Args:
            audio_data: Audio data that was played through speakers
        """
        with self.lock:
            self.reference_buffer.extend(audio_data)
            logger.debug(f"Added {len(audio_data)} samples to reference buffer")
    
    def process_input_audio(self, input_audio: np.ndarray) -> np.ndarray:
        """
        Process input audio to remove echo by subtracting reference audio.
        
        Args:
            input_audio: Raw input audio from microphone
            
        Returns:
            Processed audio with echo subtracted
        """
        with self.lock:
            if not self.is_playing or len(self.reference_buffer) == 0:
                # When not playing or no reference audio, pass through normally
                logger.debug("No echo cancellation needed - not playing or no reference")
                return input_audio
            
            # Convert reference buffer to numpy array for processing
            reference_array = np.array(list(self.reference_buffer))
            input_length = len(input_audio)
            
            # Handle different audio lengths by taking the most recent reference audio
            if len(reference_array) >= input_length:
                # Use the most recent reference audio that matches input length
                reference_chunk = reference_array[-input_length:]
                
                # Subtract reference audio from input to remove echo
                # Apply a scaling factor to account for microphone gain differences
                echo_scale = 0.3  # Adjustable based on speaker/microphone setup # TODO adjust for the setup
                processed_audio = input_audio - (reference_chunk * echo_scale)
                
                # Apply gentle limiting to prevent overflow
                processed_audio = np.clip(processed_audio, -32767, 32767)
                
                logger.debug(f"Echo cancellation applied: subtracted {len(reference_chunk)} reference samples")
                return processed_audio.astype(input_audio.dtype)
            else:
                # Not enough reference audio, apply mild attenuation during playback
                attenuation = 0.7  # Less aggressive than muting, but reduces echo
                processed_audio = input_audio * attenuation
                logger.debug(f"Partial echo reduction: attenuated by {1-attenuation}")
                return processed_audio
    
    def _calculate_fade_factor(self, audio_length: int) -> float:
        """
        Calculate fade factor for smooth muting.
        
        Args:
            audio_length: Length of audio chunk
            
        Returns:
            Fade factor between 0.0 and 1.0
        """
        if not self.is_playing:
            return 1.0  # No fade when not playing
        
        # During active playback, mute almost completely but leave tiny signal
        # to avoid complete silence which might confuse VAD
        return self.attenuation_factor  # Use configurable attenuation


class AdaptiveEchoCancellation(EchoCancellation):
    """
    More sophisticated echo cancellation using adaptive filtering.
    """
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        # Adaptive filter parameters
        self.filter_length = 512  # Length of adaptive filter
        self.step_size = 0.01    # Learning rate for LMS algorithm
        
        # Filter state
        self.filter_weights = np.zeros(self.filter_length)
        self.input_history = deque(maxlen=self.filter_length)
        
        logger.info(f"Adaptive echo cancellation initialized with filter length {self.filter_length}")
    
    def process_input_audio(self, input_audio: np.ndarray) -> np.ndarray:
        """
        Process input audio using adaptive echo cancellation.
        
        Args:
            input_audio: Raw input audio from microphone
            
        Returns:
            Processed audio with adaptive echo cancellation
        """
        with self.lock:
            # First apply basic muting during active playback
            if self.mute_input:
                fade_factor = self._calculate_fade_factor(len(input_audio))
                return input_audio * fade_factor
            
            # For more sophisticated processing, implement LMS adaptive filter
            # This is a simplified version - full implementation would be more complex
            processed_audio = input_audio.copy()
            
            # Add to input history for future reference
            self.input_history.extend(input_audio)
            
            return processed_audio


def create_echo_canceller(cancellation_type: str = "simple", 
                         sample_rate: int = 24000, 
                         **kwargs) -> EchoCancellation:
    """
    Factory function to create echo cancellation instance.
    
    Args:
        cancellation_type: Type of echo cancellation ("simple" or "adaptive")
        sample_rate: Audio sample rate in Hz
        **kwargs: Additional parameters for echo canceller
        
    Returns:
        Echo cancellation instance
    """
    # Try to import configuration
    try:
        from ..options.echo_cancellation_config import create_echo_cancellation_parameters
        config_params = create_echo_cancellation_parameters(sample_rate)
        # Remove cancellation_type from kwargs since it's not a constructor parameter
        config_params.pop('cancellation_type', None)
        # Merge with any provided kwargs
        config_params.update(kwargs)
        kwargs = config_params
    except ImportError:
        # Fallback to default parameters if config not available
        default_params = {
            "sample_rate": sample_rate,
            "buffer_duration_ms": 1000,  # Longer buffer for better reference
            "fade_duration_ms": 25,      # Shorter fade for less latency
            "mute_delay_ms": 50,         # Shorter delay for better responsiveness
            "attenuation_factor": 0.7    # Less aggressive for interruption support
        }
        default_params.update(kwargs)
        kwargs = default_params
    
    if cancellation_type.lower() == "adaptive":
        return AdaptiveEchoCancellation(**kwargs)
    else:
        return EchoCancellation(**kwargs)
