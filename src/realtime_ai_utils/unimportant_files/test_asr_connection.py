#!/usr/bin/env python3
"""
Test the actual ASR server connection to debug the subprotocol issue.
"""

import asyncio
import json
import logging
import threading
import time
import sys
import os

# Add the current directory to the path for imports
sys.path.append(os.path.dirname(__file__))

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)


def test_asr_server_connection():
    """Test connection to the actual ASR server."""
    import websocket
    
    connection_successful = False
    
    def on_open(ws):
        nonlocal connection_successful
        logger.info("✅ Connected to ASR server successfully!")
        connection_successful = True
        
        # Send a session update like the real client would
        session_update = {
            "event_id": "test_event_1",
            "type": "session.update",
            "session": {
                "modalities": ["text", "audio"],
                "instructions": "You are a helpful assistant.",
                "voice": "alloy",
                "input_audio_format": "pcm16",
                "output_audio_format": "pcm16",
                "turn_detection": {
                    "type": "server_vad",
                    "threshold": 0.5,
                    "prefix_padding_ms": 300,
                    "silence_duration_ms": 200
                }
            }
        }
        logger.info("📤 Sending session.update event")
        ws.send(json.dumps(session_update))
    
    def on_message(ws, message):
        try:
            data = json.loads(message)
            event_type = data.get('type', 'unknown')
            logger.info(f"📨 Received event: {event_type}")
            
            if event_type == "session.updated":
                logger.info("✅ Session updated successfully!")
                # Test is complete
                ws.close()
            
        except Exception as e:
            logger.error(f"Error parsing message: {e}")
    
    def on_error(ws, error):
        logger.error(f"❌ WebSocket error: {error}")
    
    def on_close(ws, close_status_code, close_msg):
        logger.info(f"🔌 Connection closed: {close_status_code} - {close_msg}")
    
    try:
        logger.info("🔌 Attempting to connect to ASR server...")
        
        # Try connection without subprotocol first
        ws = websocket.WebSocketApp(
            "ws://localhost:8765",
            on_open=on_open,
            on_message=on_message,
            on_error=on_error,
            on_close=on_close
        )
        
        # Run with timeout
        ws.run_forever(ping_interval=30, ping_timeout=10)
        
        return connection_successful
        
    except Exception as e:
        logger.error(f"❌ Connection failed: {e}")
        return False


def test_with_subprotocol():
    """Test connection with realtime subprotocol."""
    import websocket
    
    def on_open(ws):
        logger.info("✅ Connected with subprotocol!")
        ws.close()
    
    def on_error(ws, error):
        logger.error(f"❌ Subprotocol connection error: {error}")
    
    def on_close(ws, close_status_code, close_msg):
        logger.info(f"🔌 Subprotocol connection closed: {close_status_code} - {close_msg}")
    
    try:
        logger.info("🔌 Testing with 'realtime' subprotocol...")
        
        ws = websocket.WebSocketApp(
            "ws://localhost:8765",
            on_open=on_open,
            on_error=on_error,
            on_close=on_close,
            subprotocols=["realtime"]
        )
        
        ws.run_forever(ping_interval=30, ping_timeout=10)
        
    except Exception as e:
        logger.error(f"❌ Subprotocol test failed: {e}")


def main():
    """Run the ASR server connection tests."""
    print("🧪 ASR Server Connection Test")
    print("=" * 40)
    print("Make sure the ASR server is running:")
    print("  python asr_integrated_server_example.py")
    print("=" * 40)
    
    # Wait a moment for user to read
    time.sleep(2)
    
    # Test 1: Connection without subprotocol
    logger.info("TEST 1: Connection without subprotocol")
    success1 = test_asr_server_connection()
    
    time.sleep(2)
    
    # Test 2: Connection with subprotocol
    logger.info("TEST 2: Connection with subprotocol")
    test_with_subprotocol()
    
    if success1:
        print("\n✅ Basic connection works!")
        print("The original error might be in the web_socket_manager configuration.")
    else:
        print("\n❌ Connection failed.")
        print("Make sure the ASR server is running first.")


if __name__ == "__main__":
    main()
