#!/usr/bin/env python3
"""
Simple audio test to verify microphone input is working
"""
import sounddevice as sd
import numpy as np
import time

def test_audio_input():
    """Test basic audio input functionality"""
    print("🎤 Testing audio input...")
    print("Speak into your microphone for 3 seconds...")
    
    try:
        # Record 3 seconds of audio
        duration = 3
        sample_rate = 16000
        
        print("Recording...")
        audio = sd.rec(int(duration * sample_rate), 
                      samplerate=sample_rate, 
                      channels=1, 
                      dtype=np.float32)
        sd.wait()
        
        # Calculate audio level
        audio_level = np.max(np.abs(audio))
        rms_level = np.sqrt(np.mean(audio**2))
        
        print(f"✅ Recording complete!")
        print(f"📊 Audio levels:")
        print(f"   Peak: {audio_level:.4f}")
        print(f"   RMS: {rms_level:.4f}")
        
        if audio_level > 0.01:
            print("🎉 Microphone is working correctly!")
            return True
        else:
            print("⚠️  Audio level is very low. Check microphone permissions or volume.")
            return False
            
    except Exception as e:
        print(f"❌ Error testing audio: {e}")
        return False

def test_vad():
    """Test Voice Activity Detection"""
    import webrtcvad
    
    print("\n🎯 Testing Voice Activity Detection...")
    
    try:
        vad = webrtcvad.Vad(1)
        
        # Record 2 seconds
        duration = 2
        sample_rate = 16000
        frame_duration = 30  # ms
        frame_size = int(sample_rate * frame_duration / 1000)
        
        print("Speak into your microphone for 2 seconds...")
        audio = sd.rec(int(duration * sample_rate), 
                      samplerate=sample_rate, 
                      channels=1, 
                      dtype=np.float32)
        sd.wait()
        
        # Test VAD on chunks
        speech_frames = 0
        total_frames = 0
        
        for i in range(0, len(audio) - frame_size, frame_size):
            frame = audio[i:i+frame_size].flatten()
            
            # Convert to PCM
            pcm = (np.clip(frame, -1.0, 1.0) * 32767).astype(np.int16)
            pcm_bytes = pcm.tobytes()
            
            if vad.is_speech(pcm_bytes, sample_rate):
                speech_frames += 1
            total_frames += 1
        
        speech_percentage = (speech_frames / total_frames) * 100
        print(f"📊 VAD Results:")
        print(f"   Speech frames: {speech_frames}/{total_frames}")
        print(f"   Speech percentage: {speech_percentage:.1f}%")
        
        if speech_percentage > 10:
            print("✅ VAD is working correctly!")
            return True
        else:
            print("⚠️  Low speech detection. Try speaking louder or closer to microphone.")
            return False
            
    except Exception as e:
        print(f"❌ Error testing VAD: {e}")
        return False

if __name__ == "__main__":
    print("🧪 Audio System Test")
    print("=" * 40)
    
    # Test basic audio input
    audio_ok = test_audio_input()
    
    if audio_ok:
        # Test VAD
        vad_ok = test_vad()
        
        if vad_ok:
            print("\n🎉 All tests passed! Your system is ready.")
            print("You can now run the main speech-to-text system:")
            print("python speechbrain_test.py")
        else:
            print("\n⚠️  VAD test failed. The system may still work but with reduced accuracy.")
    else:
        print("\n❌ Audio input test failed. Please check:")
        print("   - Microphone permissions")
        print("   - Microphone is connected and working")
        print("   - System audio settings")
