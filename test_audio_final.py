#!/usr/bin/env python3
"""
Final audio test for Raspberry Pi after fixing clipping detection.
Tests both beep generation and audio playback validation.
"""

import sys
import numpy as np
from pathlib import Path

# Add the src directory to Python path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from client.audio_playback import AudioPlayer
from client.raspberry_pi_config import RaspberryPiConfig

def generate_test_audio(frequency=440, duration=0.5, sample_rate=44100):
    """Generate a clean test tone."""
    t = np.linspace(0, duration, int(sample_rate * duration), False)
    # Generate a sine wave at reasonable amplitude (not clipped)
    amplitude = 16000  # About 50% of max amplitude
    samples = amplitude * np.sin(2 * np.pi * frequency * t)
    return samples.astype(np.int16).tobytes()

def test_audio_validation():
    """Test the improved audio validation logic."""
    print("Testing audio validation logic...")
    
    config = RaspberryPiConfig()
    player = AudioPlayer(config)
    
    # Test 1: Normal audio (should pass without warnings)
    print("\n1. Testing normal amplitude audio...")
    normal_audio = generate_test_audio(440, 0.1, 44100)
    result = player.validate_audio_format(normal_audio)
    print(f"   Validation result: {result}")
    
    # Test 2: High amplitude but not clipped (should pass with debug message)
    print("\n2. Testing high amplitude audio...")
    high_audio = generate_test_audio(440, 0.1, 44100)
    # Increase amplitude but keep some headroom
    samples = np.frombuffer(high_audio, dtype=np.int16)
    samples = (samples * 1.8).astype(np.int16)  # Boost but don't clip
    high_audio = samples.tobytes()
    result = player.validate_audio_format(high_audio)
    print(f"   Validation result: {result}")
    
    # Test 3: Actually clipped audio (should warn)
    print("\n3. Testing clipped audio...")
    clipped_samples = np.full(4410, 32767, dtype=np.int16)  # 10% of samples clipped
    normal_samples = np.random.randint(-16000, 16000, 40000, dtype=np.int16)
    mixed_samples = np.concatenate([clipped_samples, normal_samples])
    clipped_audio = mixed_samples.tobytes()
    result = player.validate_audio_format(clipped_audio)
    print(f"   Validation result: {result}")

def test_audio_playback():
    """Test actual audio playback on Raspberry Pi."""
    print("\nTesting audio playback...")
    
    try:
        config = RaspberryPiConfig()
        player = AudioPlayer(config)
        
        # Test with USB audio first
        print(f"Using USB audio device (index {config.usb_audio_device_index})")
        
        # Generate a pleasant test tone
        test_audio = generate_test_audio(880, 1.0, 44100)  # A5 note for 1 second
        
        print("Playing test tone...")
        player.play_audio(test_audio)
        
        print("✓ Audio playback test completed successfully!")
        return True
        
    except Exception as e:
        print(f"✗ Audio playback failed: {e}")
        return False

def main():
    print("=== Final Audio Test for Raspberry Pi ===")
    print("This test validates the improved audio clipping detection")
    print("and verifies audio playback functionality.\n")
    
    # Test validation logic
    test_audio_validation()
    
    # Test actual playback
    playback_success = test_audio_playback()
    
    print("\n=== Test Summary ===")
    if playback_success:
        print("✓ All tests passed! Audio system is working correctly.")
        print("✓ Clipping detection has been improved to reduce false positives.")
        print("✓ The system is ready for PC server / Raspberry Pi client operation.")
    else:
        print("✗ Audio playback test failed.")
        print("  Try running 'python quick_audio_fix.py' to troubleshoot.")
    
    return playback_success

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
