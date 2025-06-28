#!/usr/bin/env python3
"""
Demo script showing how to use the RealtimeWebSocketServer with your existing components.
This integrates the server with your realtime_ai_utils package.
"""

import logging
import time
import threading
import sys
import os

# Add the parent directory to the path so we can import the modules
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from web_socket_manager import WebSocketManager
from websocket_server import RealtimeWebSocketServer
from realtime_ai_options import RealtimeAIOptions
from realtime_ai_service_manager import RealtimeAIServiceManager

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class IntegratedRealtimeServer:
    """
    Integration example showing how to use the WebSocket server 
    with your existing realtime AI components.
    """
    
    def __init__(self, host: str = "localhost", port: int = 8765):
        self.host = host
        self.port = port
        
        # Initialize your existing components
        self.options = RealtimeAIOptions(
            api_key="your-api-key-here",  # Replace with actual key
            model="gpt-4o-realtime-preview",
            modalities=["text", "audio"],
            instructions="You are a helpful assistant.",
            voice="alloy"
        )
        
        self.service_manager = RealtimeAIServiceManager(self.options)
        self.websocket_manager = WebSocketManager(self.options, self.service_manager)
        
        # Initialize the WebSocket server
        self.websocket_server = RealtimeWebSocketServer(host=host, port=port)
        
    def start(self):
        """Start the integrated server."""
        logger.info("Starting integrated Realtime AI server...")
        
        try:
            # Start the WebSocket server
            self.websocket_server.start_server()
            
            # Give the server a moment to start
            time.sleep(1)
            
            logger.info(f"Server is running on {self.host}:{self.port}")
            logger.info("You can now connect clients to this server!")
            logger.info("The server will handle OpenAI Realtime API events and route them through your components.")
            
        except Exception as e:
            logger.error(f"Failed to start server: {e}")
            raise
        
    def stop(self):
        """Stop the integrated server."""
        logger.info("Stopping integrated server...")
        try:
            self.websocket_server.stop_server()
        except Exception as e:
            logger.error(f"Error stopping server: {e}")
        
    def run_forever(self):
        """Run the server until interrupted."""
        try:
            self.start()
            
            logger.info("Server started successfully. Press Ctrl+C to stop.")
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            logger.info("Received interrupt signal")
        except Exception as e:
            logger.error(f"Server error: {e}")
        finally:
            self.stop()


def main():
    """Main function."""
    print("🚀 Starting Integrated Realtime AI WebSocket Server")
    print("=" * 50)
    print("This server implements the OpenAI Realtime API protocol")
    print("and integrates with your existing realtime_ai_utils components.")
    print()
    print("Features:")
    print("• WebSocket server compatible with OpenAI Realtime API")
    print("• Event handling for audio, text, and conversation management")
    print("• Integration points for ASR, LLM, and TTS processing")
    print("• Proper event flow and response generation")
    print()
    print("To test the server:")
    print("1. Run this script to start the server")
    print("2. In another terminal, run the test client:")
    print("   python websocket_client_test.py")
    print()
    print("Press Ctrl+C to stop the server")
    print("=" * 50)
    
    # Create and run the integrated server
    server = IntegratedRealtimeServer(host="localhost", port=8765)
    server.run_forever()


if __name__ == "__main__":
    main()
