#!/usr/bin/env python3
"""
Simple test script to verify the WebSocket server works without integration issues.
"""

import logging
import time
import sys
import os

# Add the current directory to the path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from websocket_server import RealtimeWebSocketServer

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def main():
    """Simple test of the WebSocket server."""
    print("🧪 Testing WebSocket Server")
    print("=" * 30)
    
    # Create server
    server = RealtimeWebSocketServer(host="localhost", port=8765)
    
    try:
        print("Starting server...")
        server.start_server()
        
        # Give it a moment to start
        time.sleep(2)
        
        print(f"✅ Server started on localhost:8765")
        print("Test it with:")
        print("  python websocket_client_test.py")
        print()
        print("Press Ctrl+C to stop...")
        
        # Keep running
        while True:
            time.sleep(1)
            
    except KeyboardInterrupt:
        print("\n🛑 Stopping server...")
    except Exception as e:
        print(f"❌ Error: {e}")
        logger.exception("Server error")
    finally:
        server.stop_server()
        print("✅ Server stopped")


if __name__ == "__main__":
    main()
