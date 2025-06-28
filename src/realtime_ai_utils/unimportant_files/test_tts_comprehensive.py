#!/usr/bin/env python3
"""
Test script to verify the improved TTS functionality.
"""

import asyncio
import logging
import sys
import os

# Add the current directory to the path for imports
sys.path.append(os.path.dirname(__file__))

from tts_utils import create_basic_tts, test_tts_engines

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def test_individual_engines():
    """Test each TTS engine individually."""
    print("🧪 Testing Individual TTS Engines")
    print("=" * 50)
    
    test_text = "Hello! This is a test of the improved text to speech system. The audio should sound clear and work consistently on multiple calls."
    
    # Test 1: Auto-selection (should pick macOS TTS on macOS)
    print("\n🔧 Testing Auto-selection:")
    auto_engine = create_basic_tts("auto")
    if auto_engine:
        try:
            audio_data = await auto_engine.text_to_audio_bytes(test_text)
            if audio_data and len(audio_data) > 0:
                print(f"✅ Auto TTS: Generated {len(audio_data)} bytes")
                with open("test_auto_tts.raw", "wb") as f:
                    f.write(audio_data)
                print("   Saved to: test_auto_tts.raw")
            else:
                print("❌ Auto TTS: Failed to generate audio")
        except Exception as e:
            print(f"❌ Auto TTS: Error - {e}")
    
    # Test 2: macOS TTS
    print("\n🍎 Testing macOS TTS:")
    macos_engine = create_basic_tts("macos", voice="Alex", rate=180)
    if macos_engine:
        try:
            audio_data = await macos_engine.text_to_audio_bytes(test_text)
            if audio_data and len(audio_data) > 0:
                print(f"✅ macOS TTS: Generated {len(audio_data)} bytes")
                with open("test_macos_tts.raw", "wb") as f:
                    f.write(audio_data)
                print("   Saved to: test_macos_tts.raw")
            else:
                print("❌ macOS TTS: Failed to generate audio")
        except Exception as e:
            print(f"❌ macOS TTS: Error - {e}")
    
    # Test 3: pyttsx3
    print("\n🔊 Testing pyttsx3:")
    pyttsx3_engine = create_basic_tts("pyttsx3", rate=150, volume=0.9)
    if pyttsx3_engine:
        try:
            audio_data = await pyttsx3_engine.text_to_audio_bytes(test_text)
            if audio_data and len(audio_data) > 0:
                print(f"✅ pyttsx3: Generated {len(audio_data)} bytes")
                with open("test_pyttsx3_tts.raw", "wb") as f:
                    f.write(audio_data)
                print("   Saved to: test_pyttsx3_tts.raw")
            else:
                print("❌ pyttsx3: Failed to generate audio")
        except Exception as e:
            print(f"❌ pyttsx3: Error - {e}")


async def test_multiple_calls():
    """Test multiple consecutive calls to verify consistency."""
    print("\n🔄 Testing Multiple Consecutive Calls")
    print("=" * 50)
    
    # Use auto-selection for best engine
    engine = create_basic_tts("auto")
    if not engine:
        print("❌ No TTS engine available")
        return
    
    test_messages = [
        "This is the first test message.",
        "Here's the second message to verify consistency.",
        "Third message should also work perfectly.",
        "Final test message to ensure no degradation."
    ]
    
    for i, message in enumerate(test_messages, 1):
        print(f"\n📢 Test {i}: '{message}'")
        try:
            audio_data = await engine.text_to_audio_bytes(message)
            if audio_data and len(audio_data) > 0:
                print(f"✅ Generated {len(audio_data)} bytes")
                
                # Save each test
                with open(f"test_multiple_{i}.raw", "wb") as f:
                    f.write(audio_data)
                print(f"   Saved to: test_multiple_{i}.raw")
            else:
                print("❌ Failed to generate audio")
                break
        except Exception as e:
            print(f"❌ Error: {e}")
            break
    
    print("\n✅ Multiple calls test completed!")


async def test_edge_cases():
    """Test edge cases and error handling."""
    print("\n🧪 Testing Edge Cases")
    print("=" * 50)
    
    engine = create_basic_tts("auto")
    if not engine:
        print("❌ No TTS engine available")
        return
    
    # Test empty string
    print("\n📝 Testing empty string:")
    audio_data = await engine.text_to_audio_bytes("")
    if not audio_data:
        print("✅ Empty string handled correctly")
    else:
        print("❌ Empty string should return empty audio")
    
    # Test very long string
    print("\n📝 Testing long string:")
    long_text = "This is a very long text to test how the TTS engine handles longer inputs. " * 10
    audio_data = await engine.text_to_audio_bytes(long_text)
    if audio_data and len(audio_data) > 0:
        print(f"✅ Long text: Generated {len(audio_data)} bytes")
    else:
        print("❌ Failed to handle long text")
    
    # Test special characters
    print("\n📝 Testing special characters:")
    special_text = "Testing numbers 123, symbols @#$%, and punctuation: Hello! How are you? Great."
    audio_data = await engine.text_to_audio_bytes(special_text)
    if audio_data and len(audio_data) > 0:
        print(f"✅ Special chars: Generated {len(audio_data)} bytes")
    else:
        print("❌ Failed to handle special characters")


def main():
    """Run all TTS tests."""
    print("🚀 TTS Engine Comprehensive Testing")
    print("=" * 60)
    print("This test will verify the improved TTS functionality")
    print("and ensure it works consistently without degradation.")
    print("=" * 60)
    
    async def run_all_tests():
        try:
            # Test individual engines
            await test_individual_engines()
            
            # Test multiple calls
            await test_multiple_calls()
            
            # Test edge cases
            await test_edge_cases()
            
            print("\n🎉 All TTS tests completed!")
            print("\nGenerated files:")
            for filename in os.listdir('.'):
                if filename.startswith('test_') and filename.endswith('.raw'):
                    size = os.path.getsize(filename)
                    print(f"  📄 {filename} ({size} bytes)")
            
            print("\n💡 To convert RAW files to WAV for playback:")
            print("  ffmpeg -f s16le -ar 24000 -ac 1 -i test_auto_tts.raw test_auto_tts.wav")
            
        except Exception as e:
            print(f"❌ Test failed: {e}")
            logger.exception("Test error")
    
    asyncio.run(run_all_tests())


if __name__ == "__main__":
    main()
