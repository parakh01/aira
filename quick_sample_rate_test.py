#!/usr/bin/env python3
"""
Quick Audio Sample Rate Test
============================

Manually test different sample rates to fix "cow mooing" audio.
Run this on your Raspberry Pi to find the correct sample rate.
"""

import sys
import numpy as np
import pyaudio
import time
from pathlib import Path

def generate_beep(frequency=440, duration=1.5, sample_rate=44100):
    """Generate a test beep."""
    t = np.linspace(0, duration, int(sample_rate * duration), False)
    amplitude = 0.3  # 30% volume
    tone = amplitude * np.sin(2 * np.pi * frequency * t)
    return (tone * 32767).astype(np.int16).tobytes()

def test_rate(sample_rate, device_index=1):
    """Test a specific sample rate."""
    print(f"\n🎵 Testing {sample_rate}Hz...")
    print("   Listen carefully - it should sound like a clear musical note")
    print("   If it sounds like a cow mooing, this rate is WRONG")
    
    try:
        p = pyaudio.PyAudio()
        
        stream = p.open(
            format=pyaudio.paInt16,
            channels=1,
            rate=sample_rate,
            output=True,
            output_device_index=device_index,
            frames_per_buffer=1024
        )
        
        # Play A4 note (440Hz)
        beep = generate_beep(440, 1.5, sample_rate)
        stream.write(beep)
        
        time.sleep(0.5)  # Brief pause
        
        # Play C5 note (523Hz)
        beep2 = generate_beep(523, 1.5, sample_rate)
        stream.write(beep2)
        
        stream.stop_stream()
        stream.close()
        p.terminate()
        
        print(f"✅ {sample_rate}Hz test completed")
        return True
        
    except Exception as e:
        print(f"❌ {sample_rate}Hz failed: {e}")
        return False

def main():
    print("🔧 Quick Audio Sample Rate Test")
    print("=" * 40)
    print("This will test different sample rates to fix 'cow mooing' audio")
    print("Listen to each test and note which one sounds like clear musical notes\n")
    
    device_idx = 1  # USB audio device
    
    # Test common sample rates
    rates_to_test = [
        16000,  # Common for voice
        22050,  # CD quality / 2
        24000,  # Professional audio
        44100,  # CD quality
        48000   # Professional standard
    ]
    
    working_rates = []
    
    for rate in rates_to_test:
        if test_rate(rate, device_idx):
            response = input(f"Did {rate}Hz sound clear? (y/n): ").lower()
            if response == 'y':
                working_rates.append(rate)
        
        input("Press Enter to continue to next rate...")
    
    print(f"\n📊 Results:")
    if working_rates:
        print(f"✅ Clear audio at: {working_rates}")
        print(f"🎯 Recommended: Use {working_rates[0]}Hz")
        print(f"\n💡 Update your raspberry_pi_config.py:")
        print(f'   Change "sample_rate": 24000,')
        print(f'   To     "sample_rate": {working_rates[0]},')
    else:
        print("❌ No clear audio found. Check:")
        print("   - Audio device connections")
        print("   - Speaker/headphone setup")
        print("   - Run 'python quick_audio_fix.py' for device detection")

if __name__ == "__main__":
    main()
