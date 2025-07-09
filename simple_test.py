#!/usr/bin/env python3
"""
Simple Connection Test
=====================

Simple test to verify the server is reachable.
"""

import socket
import sys
from pathlib import Path

# Add the parent directory to the path so we can import from src
sys.path.append(str(Path(__file__).parent))

try:
    from src.client.pi_client_config import get_server_config
except ImportError:
    print("❌ Could not import pi_client_config. Make sure you're in the right directory.")
    sys.exit(1)

def test_connection():
    """Test basic connection to the server."""
    config = get_server_config()
    host = config["host"]
    port = config["port"]
    
    print(f"🧪 Testing connection to {host}:{port}")
    
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(5)
        result = sock.connect_ex((host, port))
        sock.close()
        
        if result == 0:
            print("✅ Connection successful! Server is reachable.")
            return True
        else:
            print("❌ Connection failed!")
            return False
    except Exception as e:
        print(f"❌ Connection error: {e}")
        return False

if __name__ == "__main__":
    test_connection()
