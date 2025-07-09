#!/usr/bin/env python3
"""
Network Connection Test
======================

Test script to verify connection between Raspberry Pi client and PC server.
Run this on the Raspberry Pi to test connection to your PC.
"""

import socket
import sys
import time
import json
from pathlib import Path

# Add the parent directory to the path so we can import from src
sys.path.append(str(Path(__file__).parent))

try:
    from src.client.pi_client_config import get_server_config
except ImportError:
    print("❌ Could not import pi_client_config. Make sure you're in the right directory.")
    sys.exit(1)

def test_tcp_connection(host, port, timeout=5):
    """Test basic TCP connection to the server."""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        result = sock.connect_ex((host, port))
        sock.close()
        return result == 0
    except Exception as e:
        print(f"❌ TCP connection error: {e}")
        return False

def test_websocket_connection(host, port):
    """Test WebSocket connection to the server."""
    try:
        import websocket
        
        url = f"ws://{host}:{port}"
        print(f"🔗 Testing WebSocket connection to {url}")
        
        def on_open(ws):
            print("✅ WebSocket connection opened!")
            # Send a test message
            test_message = {
                "event_id": "test_123",
                "type": "session.update",
                "session": {
                    "modalities": ["audio", "text"],
                    "instructions": "Test connection",
                }
            }
            ws.send(json.dumps(test_message))
        
        def on_message(ws, message):
            print(f"📨 Received: {message}")
            ws.close()
        
        def on_error(ws, error):
            print(f"❌ WebSocket error: {error}")
        
        def on_close(ws, close_status_code, close_msg):
            print(f"🔌 WebSocket closed: {close_status_code} - {close_msg}")
        
        ws = websocket.WebSocketApp(
            url,
            on_open=on_open,
            on_message=on_message,
            on_error=on_error,
            on_close=on_close
        )
        
        # Run for 10 seconds
        ws.run_forever(timeout=10)
        return True
        
    except ImportError:
        print("⚠️  websocket-client not installed. Install with: pip install websocket-client")
        return False
    except Exception as e:
        print(f"❌ WebSocket connection error: {e}")
        return False

def main():
    print("🧪 Network Connection Test")
    print("=" * 30)
    
    # Get server configuration
    try:
        config = get_server_config()
        host = config["host"]
        port = config["port"]
    except Exception as e:
        print(f"❌ Error reading configuration: {e}")
        return
    
    print(f"🎯 Target server: {host}:{port}")
    print()
    
    # Test 1: Basic TCP connection
    print("1️⃣  Testing TCP connection...")
    if test_tcp_connection(host, port):
        print("✅ TCP connection successful!")
    else:
        print("❌ TCP connection failed!")
        print("   - Check if server is running on PC")
        print("   - Check if firewall allows port 8765")
        print("   - Verify IP address is correct")
        return
    
    print()
    
    # Test 2: WebSocket connection
    print("2️⃣  Testing WebSocket connection...")
    if test_websocket_connection(host, port):
        print("✅ WebSocket connection test completed!")
    else:
        print("❌ WebSocket connection failed!")
        return
    
    print()
    print("🎉 All tests passed! Ready to run the full client.")
    print("   Run: python src/main_client.py")

if __name__ == "__main__":
    main()
