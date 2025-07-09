#!/usr/bin/env python3
"""
TTS Mode Switcher - Utility for switching between streaming and non-streaming TTS modes

This script provides easy commands to switch between different TTS modes based on use case.
"""

import sys
import os
from pathlib import Path

# Add the parent directory to the path so we can import from src
sys.path.append(str(Path(__file__).parent / "src"))

try:
    from src.options.streaming_config import streaming_config
    from src.common.colored_logging import get_colored_logger
except ImportError:
    print("❌ Error: Could not import AIRA modules. Make sure you're running from the project root.")
    sys.exit(1)

logger = get_colored_logger(__name__)

class TTSModeManager:
    """Manages TTS mode switching between streaming and non-streaming"""
    
    def __init__(self):
        self.config = streaming_config
    
    def show_current_status(self):
        """Display current TTS configuration"""
        print("\n🔧 Current TTS Configuration:")
        print("=" * 40)
        print(f"📡 Streaming Mode: {self.config.tts_streaming}")
        print(f"📦 Sentence Streaming: {self.config.tts_sentence_streaming}")
        print(f"🎭 Quality Level: {self.config.tts_quality_level}")
        print(f"🔧 Engine Preference: {self.config.tts_engine_preference}")
        print(f"⏱️  Chunk Size: {self.config.tts_chunk_size_ms}ms")
        print(f"⚡ Response Delay: {self.config.response_delay_ms}ms")
        
        if self.config.tts_streaming:
            print("\n⚡ STREAMING TTS MODE ACTIVE")
            print("  ✅ Real-time audio chunks")
            print("  ✅ Lower latency")
            print("  ✅ Progressive playback")
        else:
            print("\n📦 NON-STREAMING TTS MODE ACTIVE")
            print("  ✅ Complete audio generation")
            print("  ✅ Higher quality")
            print("  ✅ Single response")
    
    def set_non_streaming_mode(self, quality="standard"):
        """Switch to non-streaming TTS mode"""
        print("\n🔄 Switching to Non-Streaming TTS Mode...")
        
        self.config.tts_streaming = False
        self.config.tts_sentence_streaming = False
        self.config.tts_quality_level = quality
        self.config.response_delay_ms = 0.5
        
        print(f"✅ Non-streaming mode enabled with '{quality}' quality")
        print("   - Complete audio generation before sending")
        print("   - Higher quality processing")
        print("   - Client collects and plays complete responses")
    
    def set_streaming_mode(self, quality="draft", latency_mode="balanced"):
        """Switch to streaming TTS mode with different latency profiles"""
        print(f"\n🔄 Switching to Streaming TTS Mode ({latency_mode})...")
        
        self.config.tts_streaming = True
        self.config.tts_sentence_streaming = True
        self.config.tts_quality_level = quality
        
        if latency_mode == "ultra_low":
            self.config.tts_chunk_size_ms = 75
            self.config.response_delay_ms = 0.25
            print("⚡ Ultra-low latency mode configured")
        elif latency_mode == "balanced":
            self.config.tts_chunk_size_ms = 150
            self.config.response_delay_ms = 0.5
            print("⚖️  Balanced latency mode configured")
        elif latency_mode == "quality":
            self.config.tts_chunk_size_ms = 300
            self.config.response_delay_ms = 2.0
            self.config.tts_sentence_streaming = False
            print("🎭 Quality-focused streaming mode configured")
        
        print(f"✅ Streaming mode enabled with '{quality}' quality")
        print("   - Real-time audio chunk generation")
        print("   - Progressive audio playback")
        print("   - Lower initial latency")
    
    def set_hybrid_mode(self):
        """Set a hybrid mode that balances quality and streaming"""
        print("\n🔄 Switching to Hybrid TTS Mode...")
        
        self.config.tts_streaming = True
        self.config.tts_sentence_streaming = True
        self.config.tts_quality_level = "standard"  # Better quality than draft
        self.config.tts_chunk_size_ms = 200         # Larger chunks for quality
        self.config.response_delay_ms = 1.0         # Slight delay for better quality
        
        print("✅ Hybrid mode enabled")
        print("   - Streaming with better quality")
        print("   - Balanced latency and audio quality")
        print("   - Suitable for most use cases")
    
    def optimize_for_use_case(self, use_case):
        """Optimize TTS settings for specific use cases"""
        print(f"\n🎯 Optimizing for use case: {use_case}")
        
        if use_case == "realtime_conversation":
            self.set_streaming_mode(quality="draft", latency_mode="ultra_low")
            print("🗣️  Optimized for real-time conversations")
            
        elif use_case == "podcast_generation":
            self.set_non_streaming_mode(quality="high")
            print("🎙️  Optimized for podcast generation")
            
        elif use_case == "voice_assistant":
            self.set_hybrid_mode()
            print("🤖 Optimized for voice assistant")
            
        elif use_case == "audiobook_reading":
            self.set_non_streaming_mode(quality="high")
            print("📚 Optimized for audiobook reading")
            
        elif use_case == "live_streaming":
            self.set_streaming_mode(quality="standard", latency_mode="balanced")
            print("📺 Optimized for live streaming")
            
        else:
            print(f"❌ Unknown use case: {use_case}")
            print("Available use cases: realtime_conversation, podcast_generation, voice_assistant, audiobook_reading, live_streaming")
    
    def benchmark_modes(self):
        """Show performance characteristics of different modes"""
        print("\n📊 TTS Mode Performance Comparison:")
        print("=" * 50)
        
        modes = [
            {
                "name": "Non-Streaming (High Quality)",
                "latency": "High (3-8s)",
                "quality": "Highest",
                "memory": "High",
                "use_case": "Podcasts, audiobooks"
            },
            {
                "name": "Streaming (Ultra-Low Latency)",
                "latency": "Lowest (1-2s)",
                "quality": "Lower",
                "memory": "Low",
                "use_case": "Real-time chat"
            },
            {
                "name": "Streaming (Balanced)",
                "latency": "Medium (1-3s)",
                "quality": "Good",
                "memory": "Medium",
                "use_case": "Voice assistants"
            },
            {
                "name": "Hybrid Mode",
                "latency": "Medium (2-4s)",
                "quality": "High",
                "memory": "Medium",
                "use_case": "Most applications"
            }
        ]
        
        for mode in modes:
            print(f"\n🔧 {mode['name']}:")
            print(f"   ⏱️  Latency: {mode['latency']}")
            print(f"   🎭 Quality: {mode['quality']}")
            print(f"   💾 Memory: {mode['memory']}")
            print(f"   🎯 Best for: {mode['use_case']}")
    
    def save_config_to_file(self):
        """Save current configuration to a backup file"""
        config_file = Path(__file__).parent / "tts_config_backup.py"
        
        config_content = f"""# TTS Configuration Backup - Generated automatically
# Current configuration as of the last change

TTS_STREAMING_MODE = {self.config.tts_streaming}
TTS_SENTENCE_STREAMING = {self.config.tts_sentence_streaming}
TTS_QUALITY_LEVEL = "{self.config.tts_quality_level}"
TTS_ENGINE_PREFERENCE = "{self.config.tts_engine_preference}"
TTS_CHUNK_SIZE_MS = {self.config.tts_chunk_size_ms}
RESPONSE_DELAY_MS = {self.config.response_delay_ms}

# To restore this configuration:
# from tts_config_backup import *
# streaming_config.tts_streaming = TTS_STREAMING_MODE
# streaming_config.tts_sentence_streaming = TTS_SENTENCE_STREAMING
# streaming_config.tts_quality_level = TTS_QUALITY_LEVEL
# streaming_config.tts_engine_preference = TTS_ENGINE_PREFERENCE
# streaming_config.tts_chunk_size_ms = TTS_CHUNK_SIZE_MS
# streaming_config.response_delay_ms = RESPONSE_DELAY_MS
"""
        
        with open(config_file, 'w') as f:
            f.write(config_content)
        
        print(f"💾 Configuration saved to: {config_file}")

def main():
    """Main CLI interface for TTS mode management"""
    manager = TTSModeManager()
    
    if len(sys.argv) < 2:
        print("🔧 AIRA TTS Mode Switcher")
        print("=" * 30)
        print("Usage: python tts_mode_switcher.py <command> [options]")
        print("\nCommands:")
        print("  status                    - Show current TTS configuration")
        print("  non-streaming [quality]   - Switch to non-streaming mode (quality: draft|standard|high)")
        print("  streaming [latency_mode]  - Switch to streaming mode (latency_mode: ultra_low|balanced|quality)")
        print("  hybrid                    - Switch to hybrid mode (balanced streaming)")
        print("  optimize <use_case>       - Optimize for specific use case")
        print("  benchmark                 - Show performance comparison")
        print("  save                      - Save current config to backup file")
        print("\nUse Cases for optimize:")
        print("  realtime_conversation, podcast_generation, voice_assistant,")
        print("  audiobook_reading, live_streaming")
        print("\nExamples:")
        print("  python tts_mode_switcher.py status")
        print("  python tts_mode_switcher.py non-streaming high")
        print("  python tts_mode_switcher.py streaming ultra_low")
        print("  python tts_mode_switcher.py optimize realtime_conversation")
        return
    
    command = sys.argv[1].lower()
    
    if command == "status":
        manager.show_current_status()
        
    elif command == "non-streaming":
        quality = sys.argv[2] if len(sys.argv) > 2 else "standard"
        if quality not in ["draft", "standard", "high"]:
            print(f"❌ Invalid quality: {quality}. Use: draft, standard, or high")
            return
        manager.set_non_streaming_mode(quality)
        manager.show_current_status()
        
    elif command == "streaming":
        latency_mode = sys.argv[2] if len(sys.argv) > 2 else "balanced"
        if latency_mode not in ["ultra_low", "balanced", "quality"]:
            print(f"❌ Invalid latency mode: {latency_mode}. Use: ultra_low, balanced, or quality")
            return
        quality = "draft" if latency_mode == "ultra_low" else "standard"
        manager.set_streaming_mode(quality, latency_mode)
        manager.show_current_status()
        
    elif command == "hybrid":
        manager.set_hybrid_mode()
        manager.show_current_status()
        
    elif command == "optimize":
        if len(sys.argv) < 3:
            print("❌ Please specify a use case. See --help for available use cases.")
            return
        use_case = sys.argv[2]
        manager.optimize_for_use_case(use_case)
        manager.show_current_status()
        
    elif command == "benchmark":
        manager.benchmark_modes()
        
    elif command == "save":
        manager.save_config_to_file()
        
    else:
        print(f"❌ Unknown command: {command}")
        print("Use 'python tts_mode_switcher.py' for help")

if __name__ == "__main__":
    main()
