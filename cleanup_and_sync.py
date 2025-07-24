#!/usr/bin/env python3
"""
Repository Cleanup and Sync Script
==================================

This script will:
1. Remove debugging/testing files from both PC and Pi
2. Sync the cleaned repository between PC and Pi
3. Verify the system still works after cleanup
"""

import os
import subprocess
import sys
from pathlib import Path

# Files to remove from PC (debugging/testing files)
DEBUG_FILES_TO_REMOVE = [
    # Root level debug files
    "fix_audio_cow_mooing.py",
    "fix_pi_audio.py", 
    "quick_audio_fix.py",
    "quick_beep_test.py",
    "quick_sample_rate_test.py",
    "simple_test.py",
    "test_audio_final.py",
    "test_audio_playback.py",
    "test_connection.py",
    "test_device.py",
    "test.wav",
    
    # Direct client debug files
    "direct_client/auto_fix_sample_rate.py",
    "direct_client/check_tts_rate.py",
    "direct_client/complete_system_test.py",
    "direct_client/debug_audio_player.py",
    "direct_client/debug_sample_rate.py",
    "direct_client/detect_usb_audio_simple.py",
    "direct_client/detect_usb_audio.py",
    "direct_client/diagnose_pi_audio.py",
    "direct_client/direct_client_auto_rate.py",
    "direct_client/direct_client_bypass.py",
    "direct_client/direct_client_final_fix.py",
    "direct_client/direct_client_no_auto.py",
    "direct_client/direct_client_stereo_fixed.py",
    "direct_client/direct_client_usb.py",
    "direct_client/final_audio_fix.py",
    "direct_client/fix_pi_alsa.py",
    "direct_client/fix_usb_audio.py",
    "direct_client/test_48khz.py",
    "direct_client/test_audio_playback.py",
    "direct_client/test_conversion_pipeline.py",
    "direct_client/test_direct_output.py",
    "direct_client/test_tts_conversion.py",
    "direct_client/test_tts_sample_rate.py",
    "direct_client/update_pi_audio_config.py",
    
    # Backup and old config files
    "direct_client/pi_client_config_updated.py",
    "direct_client/usb_audio_config_updated.py",
    "direct_client/asoundrc_usb",
]

# Files to keep (production files)
PRODUCTION_FILES_TO_KEEP = [
    # Core application files
    "src/main_server.py",
    "src/main_client.py", 
    "src/main_with_keyword.py",
    
    # Direct client production files
    "direct_client/direct_client_fixed.py",  # Main working client
    "direct_client/ai_service_client_fixed.py",  # Fixed AI service
    "direct_client/pi_client_config.py",  # Configuration
    
    # Essential documentation
    "README.md",
    "TTS_COMPLETE_GUIDE.md",
    "requirements*.txt",
    
    # Production setup scripts
    "tts_mode_switcher.py",
    "setup_pi_client.py",
]

def remove_debug_files_pc():
    """Remove debug files from PC."""
    print("🧹 Cleaning up debug files on PC...")
    print("=" * 50)
    
    removed_count = 0
    base_path = Path("/Users/parakh/aira")
    
    for file_path in DEBUG_FILES_TO_REMOVE:
        full_path = base_path / file_path
        
        if full_path.exists():
            try:
                if full_path.is_file():
                    full_path.unlink()
                    print(f"✅ Removed: {file_path}")
                    removed_count += 1
                elif full_path.is_dir():
                    import shutil
                    shutil.rmtree(full_path)
                    print(f"✅ Removed directory: {file_path}")
                    removed_count += 1
            except Exception as e:
                print(f"❌ Failed to remove {file_path}: {e}")
        else:
            print(f"⚠️  Not found: {file_path}")
    
    # Remove __pycache__ directories
    for pycache_dir in base_path.rglob("__pycache__"):
        try:
            import shutil
            shutil.rmtree(pycache_dir)
            print(f"✅ Removed: {pycache_dir.relative_to(base_path)}")
            removed_count += 1
        except Exception as e:
            print(f"❌ Failed to remove {pycache_dir}: {e}")
    
    print(f"\n📊 PC cleanup summary: {removed_count} items removed")
    return removed_count > 0

def remove_debug_files_pi():
    """Remove debug files from Raspberry Pi."""
    print("\n🧹 Cleaning up debug files on Pi...")
    print("=" * 50)
    
    # Create remote cleanup script
    cleanup_script = """#!/bin/bash
cd /home/carry/aira

# Remove debug files
files_to_remove=(
    "fix_audio_cow_mooing.py"
    "fix_pi_audio.py"
    "quick_audio_fix.py"
    "quick_beep_test.py"
    "quick_sample_rate_test.py"
    "simple_test.py"
    "test_audio_final.py"
    "test_audio_playback.py"
    "test_connection.py"
    "test_device.py"
    "test.wav"
    "direct_client/auto_fix_sample_rate.py"
    "direct_client/check_tts_rate.py"
    "direct_client/complete_system_test.py"
    "direct_client/debug_audio_player.py"
    "direct_client/debug_sample_rate.py"
    "direct_client/detect_usb_audio_simple.py"
    "direct_client/detect_usb_audio.py"
    "direct_client/diagnose_pi_audio.py"
    "direct_client/direct_client_auto_rate.py"
    "direct_client/direct_client_bypass.py"
    "direct_client/direct_client_final_fix.py"
    "direct_client/direct_client_no_auto.py"
    "direct_client/direct_client_stereo_fixed.py"
    "direct_client/direct_client_usb.py"
    "direct_client/final_audio_fix.py"
    "direct_client/fix_pi_alsa.py"
    "direct_client/fix_usb_audio.py"
    "direct_client/test_48khz.py"
    "direct_client/test_audio_playback.py"
    "direct_client/test_conversion_pipeline.py"
    "direct_client/test_direct_output.py"
    "direct_client/test_tts_conversion.py"
    "direct_client/test_tts_sample_rate.py"
    "direct_client/update_pi_audio_config.py"
    "direct_client/pi_client_config_updated.py"
    "direct_client/usb_audio_config_updated.py"
    "direct_client/asoundrc_usb"
)

removed_count=0
for file in "${files_to_remove[@]}"; do
    if [ -f "$file" ]; then
        rm "$file" && echo "✅ Removed: $file" && ((removed_count++))
    elif [ -d "$file" ]; then
        rm -rf "$file" && echo "✅ Removed directory: $file" && ((removed_count++))
    else
        echo "⚠️  Not found: $file"
    fi
done

# Remove __pycache__ directories
find . -name "__pycache__" -type d -exec rm -rf {} + 2>/dev/null || true
find . -name "__pycache__" -type d | wc -l | xargs -I {} echo "✅ Removed {} __pycache__ directories"

echo "📊 Pi cleanup summary: $removed_count items removed"
"""
    
    try:
        # Execute cleanup on Pi
        cmd = [
            'ssh', 'carry@192.168.0.117',
            f'bash -c \'{cleanup_script}\''
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        print(result.stdout)
        
        if result.stderr:
            print("Warnings:", result.stderr)
        
        return result.returncode == 0
        
    except Exception as e:
        print(f"❌ Error cleaning Pi: {e}")
        return False

def sync_pc_to_pi():
    """Sync cleaned PC repository to Pi."""
    print("\n🔄 Syncing PC → Pi...")
    print("=" * 30)
    
    try:
        # Use rsync to sync, excluding certain files
        cmd = [
            'rsync', '-avz', '--delete',
            '--exclude=__pycache__',
            '--exclude=*.pyc',
            '--exclude=.git',
            '--exclude=.DS_Store',
            '--exclude=*.log',
            '/Users/parakh/aira/',
            'carry@192.168.0.117:/home/carry/aira/'
        ]
        
        print("Running rsync...")
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        
        if result.returncode == 0:
            print("✅ Sync completed successfully")
            print("📤 Synced files:")
            # Show sync summary
            lines = result.stdout.split('\n')
            file_count = len([l for l in lines if l and not l.startswith('sent') and not l.startswith('total')])
            print(f"   {file_count} files synchronized")
            return True
        else:
            print(f"❌ Sync failed: {result.stderr}")
            return False
            
    except Exception as e:
        print(f"❌ Error during sync: {e}")
        return False

def verify_system_works():
    """Verify the system still works after cleanup."""
    print("\n🧪 Verifying system functionality...")
    print("=" * 40)
    
    try:
        # Test that main files exist and are valid Python
        test_cmd = [
            'ssh', 'carry@192.168.0.117',
            'cd /home/carry/aira && python3 -c "import direct_client.direct_client_fixed; import direct_client.ai_service_client_fixed; import direct_client.pi_client_config; print(\'✅ All imports successful\')"'
        ]
        
        result = subprocess.run(test_cmd, capture_output=True, text=True, timeout=30)
        
        if result.returncode == 0:
            print("✅ Python imports work correctly")
            print(result.stdout)
        else:
            print(f"❌ Import test failed: {result.stderr}")
            return False
        
        # Test audio configuration
        audio_test_cmd = [
            'ssh', 'carry@192.168.0.117',
            'cd /home/carry/aira && python3 -c "from direct_client.pi_client_config import get_ai_service_config; config = get_ai_service_config(); print(f\'✅ Audio config loaded: {config.usb_sample_rate}Hz\')"'
        ]
        
        result = subprocess.run(audio_test_cmd, capture_output=True, text=True, timeout=30)
        
        if result.returncode == 0:
            print("✅ Audio configuration loads correctly")
            print(result.stdout)
        else:
            print(f"❌ Audio config test failed: {result.stderr}")
            return False
        
        return True
        
    except Exception as e:
        print(f"❌ Error verifying system: {e}")
        return False

def create_production_readme():
    """Create a clean production README."""
    readme_content = """# AIRA - AI Voice Assistant

## Production Setup

### Raspberry Pi Client

The main client application is located in `direct_client/direct_client_fixed.py`.

#### Quick Start
```bash
cd /home/carry/aira/direct_client
source ~/.pyenv/versions/realtime/bin/activate
python3 direct_client_fixed.py
```

#### Configuration
- Audio configuration: `direct_client/pi_client_config.py`
- TTS settings: `tts_mode_switcher.py`

### Key Components

1. **Audio Pipeline**
   - USB microphone input (48kHz stereo)
   - Speech-to-text (Whisper, 24kHz)
   - AI response generation (OpenAI GPT)
   - Text-to-speech (OpenAI TTS, 24kHz)
   - USB speaker output (48kHz stereo)

2. **Sample Rate Handling**
   - Automatic conversion between 24kHz (AI services) and 48kHz (USB audio)
   - Fixed stereo audio support

### Audio Issues Fixed
- ✅ Stereo sample calculation corrected
- ✅ USB audio device configuration
- ✅ Sample rate auto-detection
- ✅ ALSA configuration optimized

### System Requirements
- Raspberry Pi with USB audio devices
- Python 3.8+
- OpenAI API key configured
- Virtual environment with required packages

For detailed setup instructions, see the original documentation.
"""
    
    try:
        with open("/Users/parakh/aira/README_PRODUCTION.md", 'w') as f:
            f.write(readme_content)
        print("✅ Created production README")
        return True
    except Exception as e:
        print(f"❌ Error creating README: {e}")
        return False

def main():
    """Main cleanup and sync function."""
    print("🔧 AIRA Repository Cleanup and Sync")
    print("=" * 50)
    print("This will:")
    print("1. Remove debug/testing files from PC")
    print("2. Remove debug/testing files from Pi") 
    print("3. Sync cleaned repository PC → Pi")
    print("4. Verify system functionality")
    print()
    
    response = input("Continue with cleanup? (y/n): ").lower()
    if response != 'y':
        print("❌ Cleanup cancelled")
        return
    
    success_count = 0
    
    # Step 1: Clean PC
    if remove_debug_files_pc():
        success_count += 1
    
    # Step 2: Clean Pi  
    if remove_debug_files_pi():
        success_count += 1
    
    # Step 3: Sync PC to Pi
    if sync_pc_to_pi():
        success_count += 1
    
    # Step 4: Verify system
    if verify_system_works():
        success_count += 1
    
    # Step 5: Create production docs
    if create_production_readme():
        success_count += 1
    
    print(f"\n" + "="*50)
    print("🎯 CLEANUP AND SYNC SUMMARY")
    print("="*50)
    print(f"✅ Completed: {success_count}/5 steps")
    
    if success_count == 5:
        print("🎉 All cleanup and sync operations completed successfully!")
        print("📋 Production files remaining:")
        print("   • direct_client/direct_client_fixed.py (main client)")
        print("   • direct_client/ai_service_client_fixed.py (AI service)")
        print("   • direct_client/pi_client_config.py (configuration)")
        print("   • src/ (core library)")
        print("   • tts_mode_switcher.py (TTS configuration)")
        print("\n🚀 System is ready for production use!")
    else:
        print("⚠️  Some operations failed. Please check the output above.")
    
    print(f"\n💡 To start the system:")
    print("   ssh carry@192.168.0.117")
    print("   cd /home/carry/aira/direct_client")
    print("   source ~/.pyenv/versions/realtime/bin/activate")
    print("   python3 direct_client_fixed.py")

if __name__ == "__main__":
    main()
