#!/usr/bin/env python3
"""
Simple Audio Playback Test
==========================

This script uses the AudioPlayer class to play simple test audio.
Useful for testing audio playback without the full client-server setup.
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
    print("Make sure you're running this from the aira directory")
    sys.exit(1)

def generate_test_tone(frequency=440, duration=2.0, sample_rate=24000, volume=0.3):
    """Generate a simple sine wave test tone."""
    samples = int(sample_rate * duration)
    t = np.linspace(0, duration, samples, False)
    
    # Generate sine wave
    tone = np.sin(2 * np.pi * frequency * t) * volume
    
    # Convert to 16-bit PCM
    audio_data = (tone * 32767).astype(np.int16).tobytes()
    
    return audio_data

def generate_sweep_tone(start_freq=200, end_freq=2000, duration=3.0, sample_rate=24000, volume=0.2):
    """Generate a frequency sweep from start_freq to end_freq."""
    samples = int(sample_rate * duration)
    t = np.linspace(0, duration, samples, False)
    
    # Linear frequency sweep
    frequency = np.linspace(start_freq, end_freq, samples)
    phase = 2 * np.pi * np.cumsum(frequency) / sample_rate
    
    # Generate sweep
    sweep = np.sin(phase) * volume
    
    # Convert to 16-bit PCM
    audio_data = (sweep * 32767).astype(np.int16).tobytes()
    
    return audio_data

def generate_speech_like_audio(duration=3.0, sample_rate=24000, volume=0.25):
    """Generate speech-like audio with multiple formants."""
    samples = int(sample_rate * duration)
    t = np.linspace(0, duration, samples, False)
    
    # Speech formants (simplified)
    f0 = 150 + 50 * np.sin(2 * np.pi * 2 * t)  # Varying fundamental frequency
    f1 = 800   # First formant
    f2 = 1200  # Second formant
    f3 = 2500  # Third formant
    
    # Generate speech-like sound
    audio = (
        0.4 * np.sin(2 * np.pi * f0 * t) +           # Fundamental
        0.3 * np.sin(2 * np.pi * f1 * t) +           # First formant
        0.2 * np.sin(2 * np.pi * f2 * t) +           # Second formant
        0.1 * np.sin(2 * np.pi * f3 * t)             # Third formant
    )
    
    # Add envelope to make it more natural
    envelope = np.exp(-t * 0.3) * (1 + 0.5 * np.sin(2 * np.pi * 3 * t))
    audio = audio * envelope * volume
    
    # Convert to 16-bit PCM
    audio_data = (audio * 32767).astype(np.int16).tobytes()
    
    return audio_data

def play_audio_chunks(player, audio_data, chunk_size=2048):
    """Play audio data in chunks (simulating streaming)."""
    print(f"Playing {len(audio_data)} bytes in {chunk_size}-byte chunks...")
    
    chunks_sent = 0
    for i in range(0, len(audio_data), chunk_size):
        chunk = audio_data[i:i + chunk_size]
        player.enqueue_audio_data(chunk)
        chunks_sent += 1
        
        # Small delay between chunks to simulate real streaming
        time.sleep(0.02)  # 20ms delay
    
    print(f"Sent {chunks_sent} chunks to audio player")

def test_sample_rates():
    """Test different sample rates to find the best one."""
    test_rates = [16000, 22050, 24000, 44100, 48000]
    config = get_raspberry_pi_audio_config()
    
    print("🧪 Testing Different Sample Rates")
    print("=" * 40)
    
    for rate in test_rates:
        print(f"\n🎵 Testing {rate}Hz...")
        
        try:
            # Create player with specific sample rate
            player = AudioPlayer(
                output_device_index=config['output_device_index'],
                sample_rate=rate,
                min_buffer_fill=1
            )
            
            player.start()
            
            # Generate and play test tone
            tone = generate_test_tone(frequency=440, duration=1.0, sample_rate=rate)
            player.enqueue_audio_data(tone)
            
            # Wait for playback
            time.sleep(1.5)
            
            player.stop()
            player.close()
            
            print(f"   ✅ {rate}Hz - Success!")
            
            # Ask user for feedback
            response = input(f"   Did {rate}Hz sound clear and natural? (y/n): ").lower()
            if response == 'y':
                print(f"   🎉 {rate}Hz sounds good!")
                return rate
            
        except Exception as e:
            print(f"   ❌ {rate}Hz - Failed: {e}")
    
    return None

def main():
    print("🎵 Simple Audio Playback Test")
    print("=" * 40)
    
    # Get Raspberry Pi audio configuration
    try:
        config = get_raspberry_pi_audio_config()
        print(f"Audio Configuration:")
        print(f"  Output Device: {config['output_device_index']}")
        print(f"  Sample Rate: {config['sample_rate']}Hz")
        print(f"  Channels: {config['channels']}")
        print()
    except Exception as e:
        print(f"❌ Error loading audio config: {e}")
        return
    
    # Test options
    tests = [
        ("Simple 440Hz Tone (2 seconds)", generate_test_tone),
        ("Frequency Sweep (200Hz to 2kHz)", generate_sweep_tone),
        ("Speech-like Audio (3 seconds)", generate_speech_like_audio),
        ("Test Different Sample Rates", test_sample_rates)
    ]
    
    print("Available Tests:")
    for i, (name, _) in enumerate(tests, 1):
        print(f"  {i}. {name}")
    print(f"  {len(tests) + 1}. Run All Tests")
    print()
    
    # Get user choice
    try:
        choice = input("Enter test number (or 'q' to quit): ").strip()
        if choice.lower() == 'q':
            return
        
        choice = int(choice)
        
        if choice == len(tests) + 1:
            # Run all tests
            selected_tests = tests[:-1]  # Exclude sample rate test for "all"
        elif 1 <= choice <= len(tests):
            if choice == 4:  # Sample rate test
                best_rate = test_sample_rates()
                if best_rate:
                    print(f"\n🎉 Best sample rate found: {best_rate}Hz")
                    print(f"Update your raspberry_pi_config.py to use this rate.")
                return
            else:
                selected_tests = [tests[choice - 1]]
        else:
            print("❌ Invalid choice")
            return
            
    except ValueError:
        print("❌ Invalid input")
        return
    
    # Create audio player
    try:
        player = AudioPlayer(
            output_device_index=config['output_device_index'],
            sample_rate=config['sample_rate'],
            min_buffer_fill=2,
            enable_wave_capture=True,  # Save to file for debugging
            output_filename="test_playback.wav"
        )
        
        # Enable auto sample rate detection
        player.enable_auto_sample_rate_detection()
        
        player.start()
        print(f"✅ Audio player started at {config['sample_rate']}Hz")
        
        # Run selected tests
        for test_name, test_func in selected_tests:
            print(f"\n🎵 Running: {test_name}")
            print("-" * len(test_name))
            
            try:
                # Generate test audio
                audio_data = test_func()
                
                # Play audio in chunks
                play_audio_chunks(player, audio_data)
                
                # Wait for playback to complete
                duration = len(audio_data) / (config['sample_rate'] * 2)  # 16-bit = 2 bytes per sample
                wait_time = duration + 1  # Add 1 second buffer
                print(f"Waiting {wait_time:.1f} seconds for playback to complete...")
                time.sleep(wait_time)
                
                print(f"✅ {test_name} completed")
                
                # Get user feedback
                response = input("Did the audio sound clear and natural? (y/n): ").lower()
                if response == 'y':
                    print("🎉 Great! Audio is working correctly.")
                else:
                    print("⚠️  Audio quality issues detected.")
                
            except Exception as e:
                print(f"❌ Error during {test_name}: {e}")
        
        # Clean up
        player.stop()
        player.close()
        
        print(f"\n💾 Audio saved to: test_playback.wav")
        print("You can analyze this file on your PC to debug audio issues.")
        
    except Exception as e:
        print(f"❌ Error creating audio player: {e}")
        print("Check your audio device configuration.")

if __name__ == "__main__":
    main()
