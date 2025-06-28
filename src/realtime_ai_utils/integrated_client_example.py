#!/usr/bin/env python3
"""
Client example that connects to the ASR Integrated Server using WebSocketManager.
This demonstrates how to use the existing client infrastructure with the custom server.
"""

import logging
import time
import base64
import wave
import threading
from realtime_ai_options import RealtimeAIOptions
from realtime_ai_service_manager import RealtimeAIServiceManager

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class IntegratedClient:
    """
    Client that connects to the ASR Integrated Server using the existing WebSocket infrastructure.
    """
    
    def __init__(self, server_host="localhost", server_port=8765):
        # Configure options for local server connection
        self.options = RealtimeAIOptions(
            api_key="dummy_key",  # Not needed for local server but required by validation
            model="gpt-4o-realtime-preview",
            modalities=["text", "audio"],
            instructions="You are a helpful assistant.",
            use_local_server=True,
            local_server_host=server_host,
            local_server_port=server_port,
            enable_auto_reconnect=True
        )
        
        self.service_manager = RealtimeAIServiceManager(self.options)
        self.connected = False
        
        # Override the validation to allow dummy API key for local server
        self.options.validate_options = lambda: None
        
    def connect(self):
        """Connect to the ASR integrated server."""
        logger.info(f"Connecting to ASR server at {self.options.local_server_host}:{self.options.local_server_port}")
        self.service_manager.connect()
        
        # Wait a moment for connection to establish
        time.sleep(2)
        self.connected = True
        
    def disconnect(self):
        """Disconnect from the server."""
        self.service_manager.disconnect()
        self.connected = False
        
    def send_audio_file(self, audio_file_path: str):
        """Send an audio file to the server for processing."""
        if not self.connected:
            logger.error("Not connected to server")
            return
            
        try:
            # Read the audio file
            with wave.open(audio_file_path, 'rb') as wav_file:
                audio_data = wav_file.readframes(wav_file.getnframes())
                
            # Send input audio buffer append event
            self.service_manager.send_event({
                "event_id": self._generate_event_id(),
                "type": "input_audio_buffer.append",
                "audio": base64.b64encode(audio_data).decode()
            })
            
            # Commit the audio buffer
            self.service_manager.send_event({
                "event_id": self._generate_event_id(),
                "type": "input_audio_buffer.commit"
            })
            
            # Create a conversation item
            item_id = f"item_{self._generate_event_id()}"
            self.service_manager.send_event({
                "event_id": self._generate_event_id(),
                "type": "conversation.item.create",
                "item": {
                    "id": item_id,
                    "type": "message",
                    "role": "user",
                    "content": [
                        {
                            "type": "input_audio",
                            "audio": base64.b64encode(audio_data).decode()
                        }
                    ]
                }
            })
            
            # Request a response
            self.service_manager.send_event({
                "event_id": self._generate_event_id(),
                "type": "response.create",
                "response": {
                    "modalities": ["text", "audio"],
                    "instructions": "Please respond to the audio input."
                }
            })
            
            logger.info(f"Sent audio file: {audio_file_path}")
            
        except Exception as e:
            logger.error(f"Error sending audio file: {e}")
    
    def send_text_message(self, text: str):
        """Send a text message to the server."""
        if not self.connected:
            logger.error("Not connected to server")
            return
            
        try:
            # Create a conversation item with text
            item_id = f"item_{self._generate_event_id()}"
            self.service_manager.send_event({
                "event_id": self._generate_event_id(),
                "type": "conversation.item.create",
                "item": {
                    "id": item_id,
                    "type": "message",
                    "role": "user",
                    "content": [
                        {
                            "type": "input_text",
                            "text": text
                        }
                    ]
                }
            })
            
            # Request a response
            self.service_manager.send_event({
                "event_id": self._generate_event_id(),
                "type": "response.create",
                "response": {
                    "modalities": ["text", "audio"],
                    "instructions": "Please respond to the text input."
                }
            })
            
            logger.info(f"Sent text message: {text}")
            
        except Exception as e:
            logger.error(f"Error sending text message: {e}")
    
    def start_audio_streaming(self):
        """Start streaming audio from microphone (placeholder for future implementation)."""
        logger.info("Audio streaming not implemented in this example")
        # TODO: Implement microphone capture and streaming
        # This would involve:
        # 1. Capturing audio from microphone in chunks
        # 2. Sending input_audio_buffer.append events continuously
        # 3. Detecting speech boundaries
        # 4. Committing audio buffer when speech ends
    
    def _generate_event_id(self):
        """Generate a unique event ID."""
        import uuid
        return str(uuid.uuid4())


def main():
    """Run the integrated client example."""
    print("🎤 Starting ASR Integrated Client")
    print("=" * 40)
    print("This client demonstrates:")
    print("• Connecting to ASR Integrated Server")
    print("• Sending audio files for processing")
    print("• Sending text messages")
    print("• Receiving responses with ASR/LLM/TTS pipeline")
    print()
    print("Make sure the ASR Integrated Server is running first!")
    print("Run: python asr_integrated_server_example.py")
    print()
    print("Commands:")
    print("  text <message>   - Send a text message")
    print("  audio <file>     - Send an audio file")
    print("  quit             - Exit the client")
    print("=" * 40)
    
    client = IntegratedClient()
    
    try:
        client.connect()
        
        while True:
            command = input("\n> ").strip()
            
            if command.lower() == "quit":
                break
            elif command.startswith("text "):
                message = command[5:]
                client.send_text_message(message)
            elif command.startswith("audio "):
                audio_file = command[6:]
                client.send_audio_file(audio_file)
            elif command == "help":
                print("Commands:")
                print("  text <message>   - Send a text message")
                print("  audio <file>     - Send an audio file")
                print("  quit             - Exit the client")
            else:
                print("Unknown command. Type 'help' for available commands.")
                
    except KeyboardInterrupt:
        print("\n🛑 Stopping client...")
    except Exception as e:
        print(f"❌ Error: {e}")
        logger.exception("Client error")
    finally:
        client.disconnect()
        print("✅ Client stopped")


if __name__ == "__main__":
    main()
