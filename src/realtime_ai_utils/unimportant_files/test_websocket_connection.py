#!/usr/bin/env python3
"""
Simple test to verify WebSocket connection works without subprotocol issues.
"""

import asyncio
import websockets
import json
import logging
import threading
import time

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def test_server():
    """Simple WebSocket server for testing."""
    async def handle_client(websocket, path):
        logger.info(f"Client connected: {websocket.remote_address}")
        try:
            async for message in websocket:
                data = json.loads(message)
                logger.info(f"Received: {data.get('type', 'unknown')}")
                
                # Echo back a simple response
                response = {
                    "type": "test_response",
                    "echo": data,
                    "status": "ok"
                }
                await websocket.send(json.dumps(response))
                
        except websockets.exceptions.ConnectionClosed:
            logger.info("Client disconnected")
        except Exception as e:
            logger.error(f"Error handling client: {e}")
    
    # Start server without subprotocols
    server = await websockets.serve(handle_client, "localhost", 8766)
    logger.info("Test server started on localhost:8766")
    return server


def test_client():
    """Test client using websocket-client library."""
    import websocket
    
    connection_successful = False
    
    def on_open(ws):
        nonlocal connection_successful
        logger.info("Client connected to server")
        connection_successful = True
        # Send a test message
        test_msg = {
            "type": "test_message",
            "content": "Hello from client!"
        }
        ws.send(json.dumps(test_msg))
    
    def on_message(ws, message):
        data = json.loads(message)
        logger.info(f"Client received: {data}")
        # Close after receiving response
        ws.close()
    
    def on_error(ws, error):
        logger.error(f"Client error: {error}")
    
    def on_close(ws, close_status_code, close_msg):
        logger.info(f"Client connection closed: {close_status_code} - {close_msg}")
    
    try:
        logger.info("Creating WebSocket connection...")
        ws = websocket.WebSocketApp(
            "ws://localhost:8766",
            on_open=on_open,
            on_message=on_message,
            on_error=on_error,
            on_close=on_close
        )
        
        # Add timeout to run_forever
        ws.run_forever(ping_interval=30, ping_timeout=10)
        
        return connection_successful
    except Exception as e:
        logger.error(f"Client connection failed: {e}")
        return False


async def main():
    """Run the test."""
    logger.info("Starting WebSocket connection test...")
    
    # Start the server
    server = await test_server()
    
    # Give server time to start
    await asyncio.sleep(2)
    
    # Run client in a thread
    client_thread = threading.Thread(target=test_client, daemon=True)
    client_thread.start()
    
    # Wait for client to finish with timeout
    client_thread.join(timeout=10)
    
    if client_thread.is_alive():
        logger.warning("Client thread did not finish in time")
    
    # Close server
    server.close()
    await server.wait_closed()
    
    logger.info("Test completed")


if __name__ == "__main__":
    asyncio.run(main())
