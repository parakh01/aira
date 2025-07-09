#!/usr/bin/env python3
"""
Raspberry Pi - PC Server Setup Script
=====================================

This script helps you configure your Raspberry Pi to connect to your PC server.
Run this script on your PC to get the IP address and setup instructions.
"""

import subprocess
import socket
import sys
import platform
from pathlib import Path

def get_local_ip():
    """Get the local IP address of this machine."""
    try:
        # Connect to a remote address to determine local IP
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        local_ip = s.getsockname()[0]
        s.close()
        return local_ip
    except Exception:
        return None

def get_network_interface_ip():
    """Get IP from network interface (platform specific)."""
    try:
        if platform.system() == "Darwin":  # macOS
            result = subprocess.run(["ipconfig", "getifaddr", "en0"], 
                                  capture_output=True, text=True)
            if result.returncode == 0:
                return result.stdout.strip()
        elif platform.system() == "Linux":
            result = subprocess.run(["hostname", "-I"], 
                                  capture_output=True, text=True)
            if result.returncode == 0:
                return result.stdout.strip().split()[0]
    except Exception:
        pass
    return None

def update_pi_config(ip_address):
    """Update the Raspberry Pi client configuration file."""
    config_file = Path(__file__).parent / "src" / "client" / "pi_client_config.py"
    
    if not config_file.exists():
        print(f"❌ Configuration file not found: {config_file}")
        return False
    
    try:
        # Read the current config
        with open(config_file, 'r') as f:
            content = f.read()
        
        # Replace the SERVER_HOST line
        lines = content.split('\n')
        for i, line in enumerate(lines):
            if line.strip().startswith('SERVER_HOST = '):
                lines[i] = f'SERVER_HOST = "{ip_address}"  # Auto-updated by setup script'
                break
        
        # Write back the updated config
        with open(config_file, 'w') as f:
            f.write('\n'.join(lines))
        
        print(f"✅ Updated {config_file}")
        return True
        
    except Exception as e:
        print(f"❌ Error updating config file: {e}")
        return False

def check_firewall():
    """Check if port 8765 is accessible."""
    print("\n🔥 Firewall Configuration:")
    print("   Make sure port 8765 is open on your PC firewall.")
    
    if platform.system() == "Darwin":  # macOS
        print("   macOS: System Preferences → Security & Privacy → Firewall → Options")
        print("   Allow incoming connections for Python or add port 8765")
    elif platform.system() == "Linux":
        print("   Linux: sudo ufw allow 8765")
        print("   or: sudo iptables -A INPUT -p tcp --dport 8765 -j ACCEPT")
    elif platform.system() == "Windows":
        print("   Windows: Windows Defender Firewall → Advanced Settings → Inbound Rules")
        print("   Add new rule for port 8765")

def main():
    print("🔧 Raspberry Pi - PC Server Setup")
    print("=" * 40)
    
    # Get local IP address
    ip_address = get_local_ip() or get_network_interface_ip()
    
    if not ip_address:
        print("❌ Could not determine your PC's IP address automatically.")
        print("   Please find it manually:")
        print("   - macOS: ipconfig getifaddr en0")
        print("   - Linux: hostname -I")
        print("   - Windows: ipconfig")
        return
    
    print(f"🌐 Your PC's IP address: {ip_address}")
    
    # Update configuration
    if update_pi_config(ip_address):
        print(f"✅ Configuration updated successfully!")
    else:
        print(f"⚠️  Please manually update src/client/pi_client_config.py")
        print(f"   Set SERVER_HOST = \"{ip_address}\"")
    
    # Show setup instructions
    print("\n📋 Setup Instructions:")
    print("=" * 40)
    print("1. ON YOUR PC:")
    print(f"   - Your IP address is: {ip_address}")
    print("   - Run: python src/main_server.py")
    print("   - Server will listen on 0.0.0.0:8765")
    
    print("\n2. ON YOUR RASPBERRY PI:")
    print("   - Copy this entire project to your Raspberry Pi")
    print("   - Install dependencies: pip install -r requirements_client.txt")
    print("   - Run audio setup: python src/client/raspberry_pi_audio_factory.py")
    print("   - Update audio indices in src/client/raspberry_pi_config.py")
    print("   - Run client: python src/main_client.py")
    
    print("\n3. NETWORK REQUIREMENTS:")
    print("   - Both devices must be on the same network")
    print("   - PC firewall must allow port 8765")
    
    check_firewall()
    
    print("\n🧪 Test Connection:")
    print(f"   From Raspberry Pi, test: telnet {ip_address} 8765")
    print("   Should connect successfully when server is running")
    
    print("\n✅ Setup complete! Start the server and then the client.")

if __name__ == "__main__":
    main()
