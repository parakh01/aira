#!/usr/bin/env python3
"""
Lightweight test version of streaming speech-to-text
Tests VAD and wake word detection without full Whisper model
"""
import sounddevice as sd
import numpy as np
import webrtcvad
from collections import deque
import time
import threading
from queue import Queue
from scipy.io.wavfile import write
import os

class LightStreamingTest:
    def __init__(self):
        # Audio parameters
        self.SAMPLE_RATE = 16000
        self.FRAME_DURATION = 30  # ms
        self.FRAME_SIZE = int(self.SAMPLE_RATE * self.FRAME_DURATION / 1000)
        
        # VAD setup
        self.vad = webrtcvad.Vad(1)
        
        # Wake word detection (simplified)
        self.wake_word = "hey aira"
        self.wake_word_detected = False
        
        # Audio buffers
        self.audio_buffer = deque()
        self.speech_buffer = deque()
        self.silence_frames = 0
        self.max_silence_frames = 30
        
        # State management
        self.is_listening = False
        self.is_recording_speech = False
        
        # Output directory
        self.output_dir = "speech_recordings"
        os.makedirs(self.output_dir, exist_ok=True)
        
        # Audio queue
        self.audio_queue = Queue()
        
        print("Light streaming test initialized!")
        
    def is_speech(self, audio_frame):
        """Check if frame contains speech using WebRTC VAD"""
        try:
            pcm = (np.clip(audio_frame, -1.0, 1.0) * 32767).astype(np.int16)
            
            if len(pcm) != self.FRAME_SIZE:
                return False
                
            pcm_bytes = pcm.tobytes()
            return self.vad.is_speech(pcm_bytes, self.SAMPLE_RATE)
        except Exception as e:
            print(f"VAD Error: {e}")
            return False
    
    def detect_wake_word(self, audio_data):
        """Simplified wake word detection - just check for sufficient audio"""
        try:
            # For testing, just check if we have enough audio energy
            rms_energy = np.sqrt(np.mean(audio_data**2))
            peak_energy = np.max(np.abs(audio_data))
            
            print(f"Wake word check - RMS: {rms_energy:.4f}, Peak: {peak_energy:.4f}")
            
            # Simple threshold-based detection (replace with actual wake word detection)
            if rms_energy > 0.01 and peak_energy > 0.05:
                print("🎯 Wake word detected! (simulated)")
                return True
                
        except Exception as e:
            print(f"Wake word detection error: {e}")
            
        return False
    
    def save_audio(self, audio_data, prefix="recording"):
        """Save audio data to file"""
        timestamp = int(time.time())
        filename = f"{self.output_dir}/{prefix}_{timestamp}.wav"
        
        audio_int16 = (np.clip(audio_data, -1.0, 1.0) * 32767).astype(np.int16)
        write(filename, self.SAMPLE_RATE, audio_int16)
        print(f"💾 Saved audio: {filename}")
        return filename
    
    def process_audio_frame(self, audio_frame):
        """Process a single audio frame"""
        self.audio_buffer.append(audio_frame)
        
        # Keep buffer manageable
        max_buffer_frames = int(3 * self.SAMPLE_RATE / self.FRAME_SIZE)
        if len(self.audio_buffer) > max_buffer_frames:
            self.audio_buffer.popleft()
        
        has_speech = self.is_speech(audio_frame)
        
        if not self.wake_word_detected:
            # Wake word detection mode
            if has_speech:
                print("🎤 Speech detected, checking for wake word...")
                
                if len(self.audio_buffer) >= 20:
                    recent_audio = np.concatenate(list(self.audio_buffer)[-20:])
                    
                    if self.detect_wake_word(recent_audio):
                        self.wake_word_detected = True
                        self.is_recording_speech = False
                        self.speech_buffer.clear()
                        print("🔴 Ready for speech input...")
        else:
            # Speech recording mode
            if has_speech:
                if not self.is_recording_speech:
                    print("🎙️ Speech started, recording...")
                    self.is_recording_speech = True
                    self.speech_buffer.clear()
                
                self.speech_buffer.append(audio_frame)
                self.silence_frames = 0
            else:
                if self.is_recording_speech:
                    self.silence_frames += 1
                    
                    if self.silence_frames < self.max_silence_frames:
                        self.speech_buffer.append(audio_frame)
                    else:
                        print("🔇 Speech ended, processing...")
                        self.process_recorded_speech()
                        
                        # Reset state
                        self.wake_word_detected = False
                        self.is_recording_speech = False
                        self.speech_buffer.clear()
                        self.silence_frames = 0
                        print("👂 Listening for wake word...")
    
    def process_recorded_speech(self):
        """Process the recorded speech"""
        if len(self.speech_buffer) == 0:
            print("No speech recorded")
            return
        
        speech_audio = np.concatenate(list(self.speech_buffer))
        audio_file = self.save_audio(speech_audio, "speech")
        
        # Calculate some stats
        duration = len(speech_audio) / self.SAMPLE_RATE
        rms_energy = np.sqrt(np.mean(speech_audio**2))
        
        print(f"✅ Recorded speech:")
        print(f"   Duration: {duration:.2f} seconds")
        print(f"   RMS Energy: {rms_energy:.4f}")
        print(f"   File: {audio_file}")
    
    def audio_callback(self, indata, frames, time, status):
        """Audio input callback"""
        if status:
            print(f"Audio status: {status}")
        
        audio_frame = indata[:, 0].copy()
        self.audio_queue.put(audio_frame)
    
    def audio_processor(self):
        """Process audio frames in separate thread"""
        while self.is_listening:
            try:
                audio_frame = self.audio_queue.get(timeout=1.0)
                self.process_audio_frame(audio_frame)
                self.audio_queue.task_done()
            except Exception:
                continue
    
    def start_listening(self):
        """Start the streaming test"""
        print("🚀 Starting light streaming test...")
        print("👂 Listening for speech (simplified wake word detection)")
        
        self.is_listening = True
        
        processor_thread = threading.Thread(target=self.audio_processor, daemon=True)
        processor_thread.start()
        
        with sd.InputStream(
            samplerate=self.SAMPLE_RATE,
            channels=1,
            blocksize=self.FRAME_SIZE,
            callback=self.audio_callback,
            dtype=np.float32
        ):
            print("🎯 System ready! Speak to test...")
            print("Press Ctrl+C to stop")
            
            try:
                while self.is_listening:
                    time.sleep(0.1)
            except KeyboardInterrupt:
                print("\n🛑 Stopping...")
                self.is_listening = False

if __name__ == "__main__":
    try:
        test_system = LightStreamingTest()
        test_system.start_listening()
    except KeyboardInterrupt:
        print("\n🛑 Test stopped")
    except Exception as e:
        print(f"❌ Error: {e}")
