#!/usr/bin/env python3
"""
Raspberry Pi Audio Diagnostics and Fix
======================================

This script diagnoses and fixes common audio playback issues on Raspberry Pi.
Run this on the Raspberry Pi to detect and resolve audio format problems.
"""

import pyaudio
import numpy as np
import sys
import time
from pathlib import Path

# Add the parent directory to the path so we can import from src
sys.path.append(str(Path(__file__).parent))

try:
    from src.client.raspberry_pi_config import get_raspberry_pi_audio_config
    from src.client.audio_playback import AudioPlayer
except ImportError:
    print("❌ Could not import audio modules. Make sure you're in the right directory.")
    sys.exit(1)

def test_audio_formats():
    """Test different audio formats and sample rates."""
    print("🔧 Audio Format Diagnostics")
    print("=" * 40)
    
    # Get current config
    config = get_raspberry_pi_audio_config()
    print(f"Current Config:")
    print(f"  Sample Rate: {config['sample_rate']}Hz")
    print(f"  Channels: {config['channels']}")
    print(f"  Output Device: {config['output_device_index']}")
    print()
    
    # Test different configurations
    test_configs = [
        {"rate": 16000, "format": pyaudio.paInt16, "channels": 1},
        {"rate": 22050, "format": pyaudio.paInt16, "channels": 1},
        {"rate": 24000, "format": pyaudio.paInt16, "channels": 1},
        {"rate": 44100, "format": pyaudio.paInt16, "channels": 1},
        {"rate": 48000, "format": pyaudio.paInt16, "channels": 1},
    ]
    
    p = pyaudio.PyAudio()
    
    print("🧪 Testing Sample Rates:")
    supported_rates = []
    
    for test_config in test_configs:
        try:
            # Test if the device supports this configuration
            device_info = p.get_device_info_by_index(config['output_device_index'])
            
            # Test opening a stream with this config
            stream = p.open(
                format=test_config["format"],
                channels=test_config["channels"],
                rate=test_config["rate"],
                output=True,
                output_device_index=config['output_device_index'],
                frames_per_buffer=1024
            )
            
            # Generate a test tone
            duration = 0.5  # seconds
            samples = int(test_config["rate"] * duration)
            frequency = 440  # Hz (A4 note)
            
            # Generate sine wave
            t = np.linspace(0, duration, samples, False)
            tone = np.sin(2 * np.pi * frequency * t) * 0.3  # 30% volume
            
            # Convert to int16
            audio_data = (tone * 32767).astype(np.int16).tobytes()
            
            print(f"  ✅ {test_config['rate']}Hz - Testing playback...")
            stream.write(audio_data)
            
            stream.stop_stream()
            stream.close()
            
            supported_rates.append(test_config["rate"])
            print(f"     ✅ Success!")
            
            # Ask user if it sounded good
            response = input(f"     Did {test_config['rate']}Hz sound clear? (y/n): ").lower()
            if response == 'y':
                print(f"     🎉 {test_config['rate']}Hz sounds good!")
            else:
                print(f"     ⚠️  {test_config['rate']}Hz has audio issues")
            
        except Exception as e:
            print(f"  ❌ {test_config['rate']}Hz - Failed: {e}")
    
    p.terminate()
    
    print(f"\n📊 Results:")
    print(f"  Supported rates: {supported_rates}")
    
    if supported_rates:
        recommended_rate = 24000 if 24000 in supported_rates else supported_rates[0]
        print(f"  Recommended rate: {recommended_rate}Hz")
        return recommended_rate
    else:
        print("  ❌ No working sample rates found!")
        return None

def test_device_info():
    """Display detailed device information."""
    print("\n🔍 Audio Device Information")
    print("=" * 40)
    
    config = get_raspberry_pi_audio_config()
    p = pyaudio.PyAudio()
    
    try:
        device_info = p.get_device_info_by_index(config['output_device_index'])
        print(f"Device: {device_info['name']}")
        print(f"Max Output Channels: {device_info['maxOutputChannels']}")
        print(f"Default Sample Rate: {device_info['defaultSampleRate']}")
        print(f"Host API: {p.get_host_api_info_by_index(device_info['hostApi'])['name']}")
        
        # Test if device supports our target format
        try:
            supported = p.is_format_supported(
                rate=24000,
                output_device=config['output_device_index'],
                output_channels=1,
                output_format=pyaudio.paInt16
            )
            print(f"Supports 24kHz/16-bit/Mono: {'✅ Yes' if supported else '❌ No'}")
        except Exception as e:
            print(f"Format support test failed: {e}")
            
    except Exception as e:
        print(f"❌ Error getting device info: {e}")
    finally:
        p.terminate()

def test_server_audio():
    """Test playback of audio similar to what the server sends."""
    print("\n🎵 Testing Server Audio Format")
    print("=" * 40)
    
    config = get_raspberry_pi_audio_config()
    
    # Create test audio similar to server output
    sample_rate = 24000
    duration = 2.0  # seconds
    samples = int(sample_rate * duration)
    
    # Generate speech-like audio (multiple frequencies)
    t = np.linspace(0, duration, samples, False)
    
    # Simulate speech formants
    audio = (
        0.3 * np.sin(2 * np.pi * 200 * t) +  # F0 (fundamental)
        0.2 * np.sin(2 * np.pi * 800 * t) +  # F1 
        0.1 * np.sin(2 * np.pi * 1200 * t)   # F2
    )
    
    # Add some envelope to make it more speech-like
    envelope = np.exp(-t * 0.5) * (1 + 0.5 * np.sin(2 * np.pi * 5 * t))
    audio = audio * envelope
    
    # Convert to 16-bit PCM (same as server)
    audio_data = (audio * 32767).astype(np.int16).tobytes()
    
    print(f"Generated {len(audio_data)} bytes of test audio (16-bit PCM, 24kHz)")
    
    # Test with AudioPlayer
    try:
        print("Testing with AudioPlayer...")
        player = AudioPlayer(
            output_device_index=config['output_device_index'],
            sample_rate=sample_rate,
            min_buffer_fill=1
        )
        
        player.start()
        
        # Feed audio in chunks (like server does)
        chunk_size = 2048  # bytes
        for i in range(0, len(audio_data), chunk_size):
            chunk = audio_data[i:i + chunk_size]
            player.enqueue_audio_data(chunk)
            time.sleep(0.05)  # Small delay between chunks
        
        # Wait for playback to finish
        time.sleep(duration + 1)
        player.stop()
        player.close()
        
        print("✅ AudioPlayer test completed")
        response = input("Did the test audio sound clear and natural? (y/n): ").lower()
        return response == 'y'
        
    except Exception as e:
        print(f"❌ AudioPlayer test failed: {e}")
        return False

def fix_audio_config(recommended_rate):
    """Update the audio configuration with the best settings."""
    print(f"\n🔧 Updating Audio Configuration")
    print("=" * 40)
    
    # Update the raspberry_pi_config.py file
    config_file = Path(__file__).parent / "src" / "client" / "raspberry_pi_config.py"
    
    if config_file.exists():
        try:
            with open(config_file, 'r') as f:
                content = f.read()
            
            # Update sample rate
            new_content = content.replace(
                'sample_rate": 24000',
                f'sample_rate": {recommended_rate}'
            )
            
            with open(config_file, 'w') as f:
                f.write(new_content)
            
            print(f"✅ Updated sample rate to {recommended_rate}Hz")
            
        except Exception as e:
            print(f"❌ Error updating config: {e}")
            print(f"Please manually update sample_rate to {recommended_rate} in:")
            print(f"  {config_file}")
    else:
        print(f"❌ Config file not found: {config_file}")

def main():
    print("🎧 Raspberry Pi Audio Diagnostics")
    print("=" * 50)
    print("This script will test audio playback and fix common issues.")
    print()
    
    # Step 1: Test device info
    test_device_info()
    
    # Step 2: Test different sample rates
    recommended_rate = test_audio_formats()
    
    if not recommended_rate:
        print("❌ No working audio configuration found!")
        print("Check your audio device connections and try again.")
        return
    
    # Step 3: Test with server-like audio
    if test_server_audio():
        print("🎉 Audio playback is working correctly!")
    else:
        print("⚠️  Audio quality issues detected.")
        
        if recommended_rate != 24000:
            print(f"Recommendation: Use {recommended_rate}Hz instead of 24kHz")
            response = input("Update configuration? (y/n): ").lower()
            if response == 'y':
                fix_audio_config(recommended_rate)
        
        print("\nAdditional troubleshooting tips:")
        print("1. Check USB audio device connections")
        print("2. Try different USB ports")
        print("3. Check audio device volume levels")
        print("4. Verify device indices with: python src/client/raspberry_pi_audio_factory.py")

if __name__ == "__main__":
    main()
