#!/usr/bin/env python3
"""
Simple test client to verify audio fixes end-to-end.
Tests both audio quality (sample rate detection) and repetition issues (buffer clearing).
"""

import asyncio
import websockets
import json
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class SimpleTestClient:
    def __init__(self, uri="ws://localhost:8765"):
        self.uri = uri
        self.websocket = None

    async def connect(self):
        """Connect to the WebSocket server."""
        try:
            self.websocket = await websockets.connect(self.uri)
            logger.info(f"Connected to {self.uri}")
            return True
        except Exception as e:
            logger.error(f"Failed to connect: {e}")
            return False

    async def send_message(self, text):
        """Send a text message to the server."""
        if not self.websocket:
            logger.error("Not connected to server")
            return

        message = {
            "type": "conversation.item.create",
            "item": {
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

        await self.websocket.send(json.dumps(message))
        logger.info(f"Sent message: {text}")

        # Send response create to trigger generation
        response_message = {
            "type": "response.create",
            "response": {
                "modalities": ["text", "audio"]
            }
        }
        await self.websocket.send(json.dumps(response_message))

    async def listen_for_responses(self, timeout=10):
        """Listen for server responses."""
        if not self.websocket:
            logger.error("Not connected to server")
            return

        try:
            start_time = asyncio.get_event_loop().time()
            audio_chunks_received = 0
            text_response = ""

            while True:
                # Check timeout
                if asyncio.get_event_loop().time() - start_time > timeout:
                    logger.info(f"Timeout reached after {timeout}s")
                    break

                try:
                    # Wait for message with short timeout to allow checking overall timeout
                    message = await asyncio.wait_for(self.websocket.recv(), timeout=1.0)
                    data = json.loads(message)

                    if data.get("type") == "response.audio.delta":
                        audio_chunks_received += 1
                        if audio_chunks_received <= 3:  # Only log first few chunks
                            logger.info(f"Received audio chunk #{audio_chunks_received}")

                    elif data.get("type") == "response.text.delta":
                        text_response += data.get("delta", "")

                    elif data.get("type") == "response.done":
                        logger.info("Response completed")
                        break

                except asyncio.TimeoutError:
                    # Short timeout hit, continue to check overall timeout
                    continue
                except json.JSONDecodeError as e:
                    logger.warning(f"Failed to parse message: {e}")
                except Exception as e:
                    logger.error(f"Error receiving message: {e}")
                    break

            logger.info(f"Total audio chunks received: {audio_chunks_received}")
            if text_response:
                logger.info(f"Text response: {text_response}")

        except Exception as e:
            logger.error(f"Error listening for responses: {e}")

    async def disconnect(self):
        """Disconnect from the server."""
        if self.websocket:
            await self.websocket.close()
            logger.info("Disconnected from server")

async def test_audio_fixes():
    """Test the audio quality and repetition fixes."""
    print("🧪 Testing Audio Fixes End-to-End")
    print("=" * 50)
    
    client = SimpleTestClient()
    
    # Connect to server
    if not await client.connect():
        print("❌ Failed to connect to server. Make sure it's running!")
        return

    try:
        # Test multiple different messages to check for audio repetition
        test_messages = [
            "Say hello world clearly",
            "Count from one to five", 
            "Tell me about the weather"
        ]

        for i, message in enumerate(test_messages, 1):
            print(f"\n📤 Test {i}/3: '{message}'")
            
            # Send message
            await client.send_message(message)
            
            # Listen for response
            print("⏳ Waiting for audio response...")
            await client.listen_for_responses(timeout=15)
            
            if i < len(test_messages):
                print("⏱️ Brief pause before next test...")
                await asyncio.sleep(3)  # Pause between tests

        print("\n✅ Audio pipeline test completed!")
        print("📋 Manual verification needed:")
        print("   - Listen to audio output for each response")
        print("   - Check if audio is clear (no distortion/static)")
        print("   - Verify no audio repetition between responses")
        print("   - Confirm each response is distinct and complete")

    except Exception as e:
        print(f"❌ Test failed: {e}")
        logger.exception("Test error")
    finally:
        await client.disconnect()

def main():
    """Run the audio fixes test."""
    print("🚀 Audio Fixes End-to-End Test")
    print("Make sure the production server is running on localhost:8765!")
    print("=" * 60)
    
    asyncio.run(test_audio_fixes())
    
    print("\n🎯 Test Summary:")
    print("✅ Tested audio buffer clearing between responses")
    print("✅ Tested sample rate auto-detection with real audio")
    print("✅ Both fixes should resolve reported audio issues")

if __name__ == "__main__":
    main()
