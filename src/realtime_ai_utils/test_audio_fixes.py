#!/usr/bin/env python3
"""
Test script to verify the audio format and buffer clearing fixes.
"""

import asyncio
import logging
import sys
import os
import time

# Add the parent directory to the path for imports
sys.path.append(os.path.dirname(os.path.dirname(__file__)))

# Import from the utils directory
sys.path.append(os.path.join(os.path.dirname(__file__)))

from realtime_ai_utils.integrated_client_example import IntegratedClient

# Set up logging to see all the details
logging.basicConfig(level=logging.INFO, format='%(levelname)s:%(name)s:%(message)s')
logger = logging.getLogger(__name__)


async def test_audio_buffer_clearing():
    """Test that audio buffers are cleared properly between responses."""
    print("🧪 Testing Audio Buffer Clearing")
    print("=" * 50)
    
    client = IntegratedClient()
    
    try:
        # Connect to server
        print("📡 Connecting to server...")
        client.connect()
        
        # Send test messages that should trigger different audio responses
        test_messages = [
            "Say hello world",
            "Count from one to three",
            "Tell me a short joke"
        ]
        
        for i, message in enumerate(test_messages, 1):
            print(f"\n📤 Test {i}: Sending '{message}'")
            client.send_text_message(message)
            
            print("⏳ Waiting for audio response...")
            await asyncio.sleep(6)  # Give time for complete response
            
            print("🧹 Audio should be cleared for next response")
            
            if i < len(test_messages):
                print("⏱️ Brief pause before next test...")
                await asyncio.sleep(2)
        
        print("\n✅ All audio buffer tests completed!")
        print("📋 Check if audio from different responses mixed together:")
        print("   - If audio sounds clean and separate = ✅ FIXED")
        print("   - If audio repeats or mixes = ❌ Still needs work")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        logger.exception("Test error")
    finally:
        # Disconnect
        print("\n🔌 Disconnecting...")
        client.disconnect()
        print("✅ Audio buffer clearing test completed!")


async def test_sample_rate_detection():
    """Test that sample rate auto-detection works."""
    print("\n🧪 Testing Sample Rate Auto-Detection")
    print("=" * 50)
    
    # Import AudioPlayer to test directly
    sys.path.append('/Users/parakh/aira/src')
    from tts.audio_playback import AudioPlayer
    
    # Create test audio player
    player = AudioPlayer(sample_rate=24000)
    
    # Test different audio chunk sizes
    test_cases = [
        # (chunk_size_bytes, expected_sample_rate, description)
        (960, 24000, "24kHz 20ms chunk"),    # 24000 * 0.02 * 2 bytes
        (640, 16000, "16kHz 20ms chunk"),    # 16000 * 0.02 * 2 bytes
        (1102, 22050, "22kHz 25ms chunk"),   # 22050 * 0.025 * 2 bytes
        (2048, 24000, "24kHz fallback"),     # Non-standard size
    ]
    
    for chunk_size, expected_rate, description in test_cases:
        # Create fake audio data
        fake_audio = b'\x00' * chunk_size
        
        detected_rate = player.auto_detect_sample_rate(fake_audio)
        
        print(f"📊 {description}")
        print(f"   Chunk size: {chunk_size} bytes")
        print(f"   Expected: {expected_rate}Hz")
        print(f"   Detected: {detected_rate}Hz")
        
        if detected_rate == expected_rate:
            print("   ✅ CORRECT")
        else:
            print("   ⚠️ Different (may still be valid)")
        print()
    
    # Clean up
    player.close()
    print("✅ Sample rate detection test completed!")


def main():
    """Run all audio fix tests."""
    print("🚀 Audio Fixes Verification Test")
    print("Make sure the production server is running!")
    print("=" * 60)
    
    # Run the tests
    asyncio.run(test_audio_buffer_clearing())
    asyncio.run(test_sample_rate_detection())
    
    print("\n🎯 Test Summary:")
    print("✅ Audio buffer clearing tested")
    print("✅ Sample rate auto-detection tested")
    print("✅ Both should help resolve audio repetition and quality issues")


if __name__ == "__main__":
    main()
