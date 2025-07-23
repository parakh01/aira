#!/usr/bin/env python3
"""
Test audio playback functionality
"""

import sys
import numpy as np
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR.parent) not in sys.path:
    sys.path.append(str(SCRIPT_DIR.parent))

from src.client.raspberry_pi_audio_factory import create_raspberry_pi_audio_player
import time

def test_audio_playback():
    """Test audio playback with a simple tone."""
    print("🔊 Testing audio playback...")
    
    # Create audio player
    audio_player = create_raspberry_pi_audio_player(
        min_buffer_fill=2,
        enable_wave_capture=False,
        sample_rate=24000
    )
    
    try:
        audio_player.start()
        print("✅ Audio player started")
        
        # Generate a simple 1-second tone at 440Hz
        sample_rate = 24000
        duration = 1.0
        frequency = 440.0
        
        t = np.linspace(0, duration, int(sample_rate * duration), False)
        tone = np.sin(2 * np.pi * frequency * t)
        
        # Convert to 16-bit PCM
        audio_data = (tone * 32767 * 0.3).astype(np.int16).tobytes()
        
        print("🎵 Playing test tone (440Hz for 1 second)...")
        audio_player.enqueue_audio_data(audio_data)
        
        # Wait for playback to complete
        time.sleep(2)
        print("✅ Audio playback test completed")
        
    finally:
        audio_player.stop()
        print("🛑 Audio player stopped")

if __name__ == "__main__":
    test_audio_playback()
