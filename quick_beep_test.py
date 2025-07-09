#!/usr/bin/env python3
"""
Quick Audio Test
===============

Minimal script to quickly test audio playback.
Just plays a simple beep to verify audio is working.
"""

import sys
import time
import numpy as np
from pathlib import Path

# Add the parent directory to the path so we can import from src
sys.path.append(str(Path(__file__).parent))

try:
    from src.client.audio_playback import AudioPlayer
    from src.client.raspberry_pi_config import get_raspberry_pi_audio_config
except ImportError as e:
    print(f"❌ Could not import audio modules: {e}")
    sys.exit(1)

def main():
    print("🔊 Quick Audio Test")
    print("=" * 20)
    
    # Get audio config
    config = get_raspberry_pi_audio_config()
    print(f"Using device {config['output_device_index']} at {config['sample_rate']}Hz")
    
    # Create audio player
    player = AudioPlayer(
        output_device_index=config['output_device_index'],
        sample_rate=config['sample_rate'],
        min_buffer_fill=1
    )
    
    try:
        player.start()
        print("✅ Audio player started")
        
        # Generate simple beep (440Hz for 1 second)
        duration = 1.0
        samples = int(config['sample_rate'] * duration)
        t = np.linspace(0, duration, samples, False)
        tone = np.sin(2 * np.pi * 440 * t) * 0.3  # 30% volume
        audio_data = (tone * 32767).astype(np.int16).tobytes()
        
        print("🎵 Playing test beep...")
        player.enqueue_audio_data(audio_data)
        
        # Wait for playback
        time.sleep(duration + 0.5)
        
        print("✅ Test completed!")
        
    except Exception as e:
        print(f"❌ Error: {e}")
    finally:
        player.stop()
        player.close()

if __name__ == "__main__":
    main()
