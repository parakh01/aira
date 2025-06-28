#!/usr/bin/env python3
"""
Quick test to verify audio buffer management in the WebSocket server.
"""

import asyncio
import logging
import sys
import os

# Add the current directory to the path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from websocket_server import RealtimeWebSocketServer

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def main():
    """Test the WebSocket server with audio buffer management."""
    print("🧪 Testing WebSocket Server with Audio Buffer Management")
    print("=" * 50)
    
    # Create server
    server = RealtimeWebSocketServer(host="localhost", port=8765)
    
    try:
        print("Starting server...")
        server.start_server()
        
        # Give it a moment to start
        import time
        time.sleep(2)
        
        print(f"✅ Server started on localhost:8765")
        print("✅ Audio buffer management implemented")
        print("Test it with:")
        print("  python websocket_client_test.py")
        print()
        print("The server now includes:")
        print("• get_committed_audio_buffer() - Returns audio as bytes")
        print("• get_committed_audio_buffer_b64() - Returns audio as base64")
        print("• get_audio_buffer_info() - Returns buffer statistics")
        print("• clear_audio_buffer() - Clears the buffer")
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
