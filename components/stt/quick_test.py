#!/usr/bin/env python3
"""
Quick test of the streaming speech-to-text system
"""
import sys
import os

# Add the current directory to Python path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from demo_stt_system import StreamingSpeechToText

def quick_test():
    """Quick test with simplified wake word detection"""
    print("🧪 Quick Test - Streaming Speech-to-Text")
    print("=" * 40)
    
    try:
        # Create system
        stt_system = StreamingSpeechToText(wake_word="hello")
        
        print("🎯 Test mode: Wake word = 'hello'")
        print("📝 Instructions:")
        print("   1. Say 'hello' clearly")
        print("   2. Wait for ready signal") 
        print("   3. Say something")
        print("   4. System will transcribe it")
        print("\n🚀 Starting in 3 seconds...")
        
        import time
        time.sleep(3)
        
        # Start the system
        stt_system.start_listening()
        
    except KeyboardInterrupt:
        print("\n✅ Test completed")
    except Exception as e:
        print(f"❌ Test failed: {e}")
        print("\n💡 Troubleshooting:")
        print("   - Check microphone permissions")
        print("   - Ensure internet connection (for Google Speech Recognition)")
        print("   - Try running: python3 test_audio.py")

if __name__ == "__main__":
    quick_test()
