#!/usr/bin/env python3
"""
Audio Device Test
================

Uses the built-in test_audio_device method from AudioPlayer
to verify audio device functionality.
"""

import sys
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
    print("🧪 Audio Device Test")
    print("=" * 20)
    
    # Get audio config
    config = get_raspberry_pi_audio_config()
    print(f"Testing device {config['output_device_index']} at {config['sample_rate']}Hz")
    
    # Create and start audio player
    player = AudioPlayer(
        output_device_index=config['output_device_index'],
        sample_rate=config['sample_rate']
    )
    
    try:
        player.start()
        print("✅ Audio player started")
        
        # Use the built-in test method
        print("🎵 Running audio device test...")
        success = player.test_audio_device()
        
        if success:
            print("🎉 Audio device test PASSED!")
            print("Your audio configuration is working correctly.")
        else:
            print("❌ Audio device test FAILED!")
            print("Check your audio device connections and configuration.")
            
    except Exception as e:
        print(f"❌ Error during test: {e}")
        
    finally:
        player.stop()
        player.close()

if __name__ == "__main__":
    main()
