#!/usr/bin/env python3
"""
Quick Audio Fix for Raspberry Pi
================================

This script applies common fixes for audio playback issues.
Run this if you're hearing distorted or random audio.
"""

import sys
from pathlib import Path

def fix_sample_rate_to_16khz():
    """Change the sample rate to 16kHz for better compatibility."""
    config_file = Path(__file__).parent / "src" / "client" / "raspberry_pi_config.py"
    
    if not config_file.exists():
        print(f"❌ Config file not found: {config_file}")
        return False
    
    try:
        with open(config_file, 'r') as f:
            content = f.read()
        
        # Replace 24000 with 16000
        if '"sample_rate": 24000' in content:
            new_content = content.replace('"sample_rate": 24000', '"sample_rate": 16000')
            
            with open(config_file, 'w') as f:
                f.write(new_content)
            
            print("✅ Changed sample rate from 24kHz to 16kHz")
            print("   This should fix most audio distortion issues.")
            return True
        else:
            print("⚠️  Sample rate setting not found or already modified")
            return False
            
    except Exception as e:
        print(f"❌ Error updating config: {e}")
        return False

def disable_auto_detection():
    """Disable automatic sample rate detection."""
    factory_file = Path(__file__).parent / "src" / "client" / "raspberry_pi_audio_factory.py"
    
    if not factory_file.exists():
        print(f"❌ Factory file not found: {factory_file}")
        return False
    
    try:
        with open(factory_file, 'r') as f:
            content = f.read()
        
        # Comment out auto-detection line
        if "player.enable_auto_sample_rate_detection()" in content:
            new_content = content.replace(
                "player.enable_auto_sample_rate_detection()",
                "# player.enable_auto_sample_rate_detection()  # Disabled for stability"
            )
            
            with open(factory_file, 'w') as f:
                f.write(new_content)
            
            print("✅ Disabled auto sample rate detection")
            print("   Audio will use fixed 16kHz rate")
            return True
        else:
            print("⚠️  Auto-detection line not found")
            return False
            
    except Exception as e:
        print(f"❌ Error updating factory: {e}")
        return False

def main():
    print("🔧 Quick Audio Fix for Raspberry Pi")
    print("=" * 40)
    print("Applying common fixes for audio distortion issues...")
    print()
    
    # Fix 1: Change to 16kHz
    if fix_sample_rate_to_16khz():
        print()
    
    # Fix 2: Disable auto-detection
    if disable_auto_detection():
        print()
    
    print("🎉 Audio fixes applied!")
    print()
    print("Next steps:")
    print("1. Restart your client: python src/main_client.py")
    print("2. Test audio playback")
    print("3. If issues persist, run: python fix_pi_audio.py")
    print()
    print("These changes set:")
    print("- Sample rate: 16kHz (most compatible)")
    print("- Auto-detection: Disabled (more stable)")

if __name__ == "__main__":
    main()
