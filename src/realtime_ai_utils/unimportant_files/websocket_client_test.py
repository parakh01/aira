#!/usr/bin/env python3
"""
Example client to test the Realtime WebSocket Server.
This demonstrates how to connect and send events to the server.
"""

import asyncio
import json
import logging
import websockets
import uuid
import base64
import base64

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class RealtimeWebSocketClient:
    """
    Example client for testing the Realtime WebSocket Server.
    """
    
    def __init__(self, uri: str = "ws://localhost:8765"):
        self.uri = uri
        self.websocket = None
        
    async def connect(self):
        """Connect to the WebSocket server."""
        try:
            self.websocket = await websockets.connect(self.uri, subprotocols=["realtime"])
            logger.info(f"Connected to {self.uri}")
            return True
        except Exception as e:
            logger.error(f"Failed to connect: {e}")
            return False
            
    async def disconnect(self):
        """Disconnect from the WebSocket server."""
        if self.websocket:
            await self.websocket.close()
            logger.info("Disconnected from server")
            
    async def send_event(self, event: dict):
        """Send an event to the server."""
        if not self.websocket:
            logger.error("Not connected to server")
            return
            
        try:
            message = json.dumps(event)
            await self.websocket.send(message)
            logger.info(f"Sent event: {event.get('type', 'unknown')}")
        except Exception as e:
            logger.error(f"Failed to send event: {e}")
            
    async def listen_for_events(self):
        """Listen for events from the server."""
        if not self.websocket:
            logger.error("Not connected to server")
            return
            
        try:
            async for message in self.websocket:
                event = json.loads(message)
                logger.info(f"Received event: {event.get('type', 'unknown')}")
                await self.handle_event(event)
        except websockets.exceptions.ConnectionClosed:
            logger.info("Connection closed by server")
        except Exception as e:
            logger.error(f"Error listening for events: {e}")
            
    async def handle_event(self, event: dict):
        """Handle events received from the server."""
        event_type = event.get("type")
        
        if event_type == "session.created":
            logger.info("Session created successfully")
            # Update session configuration
            await self.update_session()
            
        elif event_type == "session.updated":
            logger.info("Session updated successfully")
            # Send some test audio
            await self.send_test_audio()
            
        elif event_type == "input_audio_buffer.committed":
            logger.info("Audio buffer committed")
            
        elif event_type == "response.created":
            logger.info("Response creation started")
            
        elif event_type == "response.audio.delta":
            logger.info("Received audio delta")
            
        elif event_type == "response.done":
            logger.info("Response completed")
            
        elif event_type == "error":
            error = event.get("error", {})
            logger.error(f"Server error: {error.get('message', 'Unknown error')}")
            
    async def update_session(self):
        """Send session update with custom configuration."""
        session_update = {
            "event_id": self.generate_event_id(),
            "type": "session.update",
            "session": {
                "modalities": ["text", "audio"],
                "instructions": "You are a helpful assistant that responds to audio input.",
                "voice": "alloy",
                "input_audio_format": "pcm16",
                "output_audio_format": "pcm16",
                "input_audio_transcription": {
                    "model": "whisper-1"
                },
                "turn_detection": {
                    "type": "server_vad",
                    "threshold": 0.5,
                    "prefix_padding_ms": 300,
                    "silence_duration_ms": 500
                },
                "tools": [],
                "tool_choice": "auto",
                "temperature": 0.8,
                "max_output_tokens": None
            }
        }
        await self.send_event(session_update)
        
    async def send_test_audio(self):
        """Send test audio data to the server."""
        # Create realistic test audio data (1 second of 16-bit silence at 24kHz)
        sample_rate = 24000
        duration_seconds = 1
        samples = sample_rate * duration_seconds
        # Generate 16-bit PCM silence
        pcm_data = b'\x00' * (samples * 2)  # 2 bytes per 16-bit sample
        
        # Encode to base64
        dummy_audio = base64.b64encode(pcm_data).decode()
        
        logger.info(f"Sending test audio: {len(pcm_data)} bytes PCM, {len(dummy_audio)} base64 chars")
        
        # Append audio to buffer
        append_event = {
            "event_id": self.generate_event_id(),
            "type": "input_audio_buffer.append",
            "audio": dummy_audio
        }
        await self.send_event(append_event)
        
        # Wait a bit then commit the buffer
        await asyncio.sleep(1)
        
        commit_event = {
            "event_id": self.generate_event_id(),
            "type": "input_audio_buffer.commit"
        }
        await self.send_event(commit_event)
        
    async def send_text_message(self, text: str):
        """Send a text message to create a conversation item."""
        create_item_event = {
            "event_id": self.generate_event_id(),
            "type": "conversation.item.create",
            "previous_item_id": None,
            "item": {
                "id": f"user_item_{self.generate_event_id()}",
                "type": "message",
                "role": "user",
                "content": [
                    {
                        "type": "input_text",
                        "text": text
                    }
                ]
            }
        }
        await self.send_event(create_item_event)
        
        # Create response
        create_response_event = {
            "event_id": self.generate_event_id(),
            "type": "response.create"
        }
        await self.send_event(create_response_event)
        
    def generate_event_id(self) -> str:
        """Generate unique event ID."""
        return str(uuid.uuid4())


async def main():
    """Main function to run the test client."""
    client = RealtimeWebSocketClient("ws://localhost:8765")
    
    # Connect to server
    if not await client.connect():
        return
        
    try:
        # Start listening for events in the background
        listen_task = asyncio.create_task(client.listen_for_events())
        
        # Wait a bit for session.created event
        await asyncio.sleep(2)
        
        # Send a text message for testing
        await client.send_text_message("Hello, this is a test message!")
        
        # Wait for the response
        await asyncio.sleep(5)
        
        # Cancel the listening task
        listen_task.cancel()
        
    except KeyboardInterrupt:
        logger.info("Interrupted by user")
    finally:
        await client.disconnect()


if __name__ == "__main__":
    print("Starting Realtime WebSocket Client test...")
    print("Make sure the server is running first!")
    asyncio.run(main())
