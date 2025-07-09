#!/usr/bin/env python3
"""
Raspberry Pi Audio Sample Rate Fixer
====================================

Fixes the "cow mooing" audio issue on Raspberry Pi by:
1. Detecting the actual audio stream sample rate
2. Testing different sample rates to find the correct one
3. Updating the configuration automatically
4. Playing test audio to verify the fix

The "cow mooing" sound is caused by sample rate mismatch.
"""

import sys
import numpy as np
import pyaudio
import threading
import time
from pathlib import Path

# Add the src directory to Python path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from src.client.audio_playback import AudioPlayer
from src.client.raspberry_pi_config import get_raspberry_pi_audio_config

def generate_test_tone(frequency=440, duration=1.0, sample_rate=44100, amplitude=0.3):
    """Generate a clean test tone at specified sample rate."""
    t = np.linspace(0, duration, int(sample_rate * duration), False)
    tone = amplitude * np.sin(2 * np.pi * frequency * t)
    return (tone * 32767).astype(np.int16).tobytes()

def test_sample_rate(device_index, sample_rate):
    """Test if a specific sample rate works with the audio device."""
    print(f"  Testing {sample_rate}Hz...", end="", flush=True)
    
    try:
        p = pyaudio.PyAudio()
        
        # Try to open stream with this sample rate
        stream = p.open(
            format=pyaudio.paInt16,
            channels=1,
            rate=sample_rate,
            output=True,
            output_device_index=device_index,
            frames_per_buffer=1024
        )
        
        # Generate and play a quick test tone
        test_audio = generate_test_tone(880, 0.5, sample_rate, 0.2)  # Quiet test
        stream.write(test_audio)
        
        # Clean up
        stream.stop_stream()
        stream.close()
        p.terminate()
        
        print(" ✓ Works!")
        return True
        
    except Exception as e:
        print(f" ✗ Failed: {e}")
        return False

def find_working_sample_rate(device_index):
    """Find the best working sample rate for the device."""
    print(f"\n🔍 Testing sample rates for device {device_index}...")
    
    # Test rates in order of preference for voice/streaming audio
    test_rates = [24000, 16000, 22050, 44100, 48000, 8000, 11025, 32000]
    
    working_rates = []
    
    for rate in test_rates:
        if test_sample_rate(device_index, rate):
            working_rates.append(rate)
    
    if working_rates:
        print(f"\n✅ Working sample rates: {working_rates}")
        # Return the first working rate (highest preference)
        return working_rates[0]
    else:
        print("\n❌ No working sample rates found!")
        return None

def detect_audio_stream_rate(audio_data):
    """Try to detect the actual sample rate of incoming audio stream."""
    # Common streaming chunk patterns for different sample rates
    chunk_patterns = {
        16000: [320, 640, 1280],      # 20ms, 40ms, 80ms chunks
        24000: [480, 960, 1920, 1024], # 20ms, 40ms, 80ms chunks + common 1024
        22050: [441, 882, 1764],      # 20ms, 40ms, 80ms chunks  
        44100: [882, 1764, 3528],     # 20ms, 40ms, 80ms chunks
        48000: [960, 1920, 3840]      # 20ms, 40ms, 80ms chunks
    }
    
    data_bytes = len(audio_data)
    samples = data_bytes // 2  # 16-bit = 2 bytes per sample
    
    print(f"\n🔍 Analyzing audio chunk: {data_bytes} bytes = {samples} samples")
    
    likely_rates = []
    for rate, patterns in chunk_patterns.items():
        for pattern in patterns:
            if abs(samples - pattern) <= 5:  # Allow small tolerance
                likely_rates.append(rate)
                print(f"  📊 Matches {rate}Hz pattern ({pattern} samples)")
    
    if likely_rates:
        # Return most common or first match
        return likely_rates[0]
    
    print("  ❓ No clear pattern match found")
    return None

def fix_raspberry_pi_audio():
    """Main function to fix Raspberry Pi audio sample rate issues."""
    print("🔧 Raspberry Pi Audio Sample Rate Fixer")
    print("=" * 50)
    
    # Get current configuration
    config = get_raspberry_pi_audio_config()
    device_idx = config.get('output_device_index', 1)
    current_rate = config.get('sample_rate', 24000)
    
    print(f"📋 Current Configuration:")
    print(f"  Device Index: {device_idx}")
    print(f"  Sample Rate: {current_rate}Hz")
    
    # Find working sample rate
    working_rate = find_working_sample_rate(device_idx)
    
    if not working_rate:
        print("\n❌ Could not find any working sample rate!")
        print("💡 Try running 'python quick_audio_fix.py' to check device setup")
        return False
    
    print(f"\n🎯 Recommended sample rate: {working_rate}Hz")
    
    # Test the recommended rate with actual AudioPlayer
    print(f"\n🧪 Testing AudioPlayer with {working_rate}Hz...")
    
    try:
        # Create AudioPlayer with detected rate
        player = AudioPlayer(output_device_index=device_idx, sample_rate=working_rate)
        player.start()
        
        # Generate test audio at the correct rate
        print("🎵 Playing test tone (should sound clear, not like a cow)...")
        test_audio = generate_test_tone(440, 2.0, working_rate, 0.4)  # A4 note for 2 seconds
        
        player.enqueue_audio_data(test_audio)
        
        # Wait for playback
        time.sleep(3)
        
        player.stop()
        player.close()
        
        print("✅ Test completed!")
        
        # Ask user if it sounded good
        print("\n❓ Did the test tone sound clear (like a musical note)?")
        print("   If it still sounds like a cow, we need to try a different rate.")
        
        response = input("Enter 'y' if it sounded good, 'n' if still distorted: ").lower()
        
        if response == 'y':
            print(f"\n🎉 Great! Audio is working correctly at {working_rate}Hz")
            
            # Update the configuration file
            update_config_file(working_rate)
            return True
        else:
            print(f"\n🔄 {working_rate}Hz didn't work. Trying other rates...")
            
            # Try other working rates
            all_working = []
            for rate in [16000, 22050, 44100, 48000]:
                if test_sample_rate(device_idx, rate):
                    all_working.append(rate)
            
            if all_working:
                print(f"🔧 Please manually test these rates: {all_working}")
                print("   Run this script again or update raspberry_pi_config.py manually")
            
            return False
            
    except Exception as e:
        print(f"❌ AudioPlayer test failed: {e}")
        return False

def update_config_file(sample_rate):
    """Update the raspberry_pi_config.py file with the correct sample rate."""
    config_file = Path(__file__).parent / "src" / "client" / "raspberry_pi_config.py"
    
    try:
        # Read the current file
        with open(config_file, 'r') as f:
            content = f.read()
        
        # Replace the sample rate
        old_line = '"sample_rate": 24000,'
        new_line = f'"sample_rate": {sample_rate},'
        
        if old_line in content:
            content = content.replace(old_line, new_line)
            
            # Write back
            with open(config_file, 'w') as f:
                f.write(content)
            
            print(f"✅ Updated {config_file} with sample rate {sample_rate}Hz")
        else:
            print(f"⚠️  Could not automatically update config file")
            print(f"   Please manually set sample_rate to {sample_rate} in raspberry_pi_config.py")
    
    except Exception as e:
        print(f"❌ Error updating config file: {e}")

def main():
    print("This script will fix the 'cow mooing' audio on Raspberry Pi")
    print("by finding and setting the correct sample rate.\n")
    
    if fix_raspberry_pi_audio():
        print("\n🎉 SUCCESS! Audio should now work correctly.")
        print("💡 You can now run your main client application.")
    else:
        print("\n❌ Could not automatically fix the audio.")
        print("💡 Try:")
        print("   1. Run 'python quick_audio_fix.py' to check basic setup")
        print("   2. Check audio device connections")
        print("   3. Manually test different sample rates")

if __name__ == "__main__":
    main()
