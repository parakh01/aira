#!/usr/bin/env python3
"""
Quick Start Example - Direct AI Client
======================================

This script demonstrates how to quickly run the Direct AI Client 
with the right configuration for your platform.
"""

import platform
import subprocess
import sys
from pathlib import Path

def get_recommended_client_type():
    """Get the recommended client type based on the current platform."""
    system = platform.system().lower()
    
    if system == "darwin":  # macOS
        return "mac"
    elif system == "linux":
        return "pi"  # Assume Raspberry Pi/Linux uses pi config
    else:
        return "pi"  # Default fallback

def check_config_file(client_type):
    """Check if the required configuration file exists."""
    config_file = f"{client_type}_client_config.py"
    config_path = Path(__file__).parent / config_file
    
    if not config_path.exists():
        print(f"❌ Configuration file missing: {config_file}")
        print(f"   Please create this file based on the template.")
        return False
    
    return True

def check_api_key(client_type):
    """Check if the API key is configured."""
    try:
        if client_type == "mac":
            from mac_client_config import OPENAI_API_KEY
        else:
            from pi_client_config import OPENAI_API_KEY
        
        if not OPENAI_API_KEY or OPENAI_API_KEY.startswith("your-api-key") or len(OPENAI_API_KEY) < 20:
            print(f"⚠️  OpenAI API key not configured in {client_type}_client_config.py")
            print(f"   Please update OPENAI_API_KEY with your actual API key")
            print(f"   Get your key from: https://platform.openai.com/account/api-keys")
            return False
        
        return True
        
    except ImportError:
        print(f"❌ Could not import configuration from {client_type}_client_config.py")
        return False

def main():
    """Main function to help users get started quickly."""
    print("🚀 Direct AI Client - Quick Start")
    print("=" * 40)
    
    # Detect platform and recommend client type
    recommended_type = get_recommended_client_type()
    system_name = platform.system()
    
    print(f"📱 Detected Platform: {system_name}")
    print(f"🎯 Recommended Client: {recommended_type}")
    print()
    
    # Check if configuration exists
    if not check_config_file(recommended_type):
        return False
    
    # Check API key
    if not check_api_key(recommended_type):
        print()
        print("💡 Once you've updated your API key, run this script again.")
        return False
    
    print("✅ Configuration looks good!")
    print()
    
    # Show audio device info
    print("🎧 Checking audio devices...")
    try:
        subprocess.run([sys.executable, "audio_device_helper.py", "--quiet"], 
                      check=False, capture_output=True)
        print("✅ Audio devices detected successfully")
    except:
        print("⚠️  Could not run audio device detection")
    
    print()
    print("🎙️  Ready to start the AI client!")
    print(f"   Command: python direct_client.py --client-type {recommended_type}")
    print()
    
    # Ask if user wants to start now
    try:
        start_now = input("🤔 Start the client now? (y/N): ").lower().strip()
        if start_now in ['y', 'yes']:
            print(f"\n🚀 Starting Direct AI Client ({recommended_type})...")
            print("Press Ctrl+C to stop")
            print("-" * 40)
            
            # Run the client
            subprocess.run([
                sys.executable, 
                "direct_client.py", 
                "--client-type", 
                recommended_type
            ])
        else:
            print("👍 Run the command above when you're ready!")
            
    except KeyboardInterrupt:
        print("\n\n👋 Goodbye!")
    
    return True

if __name__ == "__main__":
    main()
