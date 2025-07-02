import asyncio
import json
import logging
import uuid
import websockets
import base64
from typing import Dict, Any, Set, List
from websockets.server import WebSocketServerProtocol
import threading
from datetime import datetime

logger = logging.getLogger(__name__)


class RealtimeWebSocketServer:
    """
    WebSocket server that mimics OpenAI's Realtime API server behavior.
    Handles client connections and processes events according to OpenAI Realtime API format.
    """
    
    def __init__(self, host: str = "localhost", port: int = 8765):
        self.host = host
        self.port = port
        self.clients: Set[WebSocketServerProtocol] = set()
        self.server = None
        self.loop = None
        self.server_thread = None
        self._running = False
        
        # Audio buffer management - per client
        self.client_audio_buffers: Dict[WebSocketServerProtocol, List[str]] = {}
        
        # Streaming processors - per client
        self.streaming_processors: Dict[WebSocketServerProtocol, Any] = {}
        
    def start_server(self):
        """Start the WebSocket server in a separate thread."""
        if self._running:
            logger.warning("Server is already running.")
            return
            
        self._running = True
        self.server_thread = threading.Thread(target=self._run_server, daemon=True)
        self.server_thread.start()
        logger.info(f"WebSocket server starting on {self.host}:{self.port}")
        
    def _run_server(self):
        """Run the server in its own event loop."""
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        
        try:
            self.loop.run_until_complete(self._start_server())
        except Exception as e:
            logger.error(f"Server error: {e}")
        finally:
            self.loop.close()
            
    async def _start_server(self):
        """Start the WebSocket server asynchronously."""
        # Make subprotocols optional to avoid negotiation errors
        self.server = await websockets.serve(
            self.handle_client,
            self.host,
            self.port
        )
        logger.info(f"WebSocket server started on {self.host}:{self.port}")
        
        try:
            await self.server.wait_closed()
        except Exception as e:
            logger.error(f"Server error: {e}")
        finally:
            if self.server:
                self.server.close()
            
    def stop_server(self):
        """Stop the WebSocket server."""
        if not self._running:
            logger.warning("Server is not running.")
            return
            
        self._running = False
        if self.loop and not self.loop.is_closed():
            if self.server:
                # Schedule server close in the event loop
                future = asyncio.run_coroutine_threadsafe(self._close_server(), self.loop)
                try:
                    future.result(timeout=5)  # Wait up to 5 seconds
                except Exception as e:
                    logger.error(f"Error closing server: {e}")
            # Stop the event loop
            self.loop.call_soon_threadsafe(self.loop.stop)
        if self.server_thread:
            self.server_thread.join(timeout=5)
        logger.info("WebSocket server stopped.")
        
    async def _close_server(self):
        """Close the server asynchronously."""
        if self.server:
            self.server.close()
            await self.server.wait_closed()
        
    async def handle_client(self, websocket: WebSocketServerProtocol):
        """Handle a new client connection."""
        logger.info(f"New client connected: {websocket.remote_address}")
        self.clients.add(websocket)
        
        # Initialize audio buffer for this client
        self.client_audio_buffers[websocket] = []
        
        # Send session.created event when client connects
        await self.send_session_created(websocket)
        
        try:
            async for message in websocket:
                await self.process_message(websocket, message)
        except websockets.exceptions.ConnectionClosed:
            logger.info(f"Client disconnected: {websocket.remote_address}")
        except Exception as e:
            logger.error(f"Error handling client {websocket.remote_address}: {e}")
        finally:
            self.clients.discard(websocket)
            # Clean up audio buffer for this client
            if websocket in self.client_audio_buffers:
                del self.client_audio_buffers[websocket]
            # Clean up streaming processor for this client
            if hasattr(self, 'streaming_processors') and websocket in self.streaming_processors:
                del self.streaming_processors[websocket]
            
    async def process_message(self, websocket: WebSocketServerProtocol, message: str):
        """Process incoming message from client."""
        try:
            event = json.loads(message)
            logger.debug(f"Received event: {event.get('type', 'unknown')}")
            
            # Route event to appropriate handler
            event_type = event.get("type")
            if event_type:
                await self.handle_event(websocket, event)
            else:
                await self.send_error(websocket, "invalid_event", "Event type is required")
                
        except json.JSONDecodeError:
            await self.send_error(websocket, "invalid_json", "Invalid JSON format")
        except Exception as e:
            logger.error(f"Error processing message: {e}")
            await self.send_error(websocket, "server_error", str(e))
            
    async def handle_event(self, websocket: WebSocketServerProtocol, event: Dict[str, Any]):
        """Handle different event types according to OpenAI Realtime API."""
        event_type = event.get("type")
        
        # Map event types to handlers
        handlers = {
            "session.update": self.handle_session_update,
            "input_audio_buffer.append": self.handle_audio_buffer_append,
            "input_audio_buffer.commit": self.handle_audio_buffer_commit,
            "input_audio_buffer.clear": self.handle_audio_buffer_clear,
            "conversation.item.create": self.handle_conversation_item_create,
            "conversation.item.truncate": self.handle_conversation_item_truncate,
            "conversation.item.delete": self.handle_conversation_item_delete,
            "response.create": self.handle_response_create,
            "response.cancel": self.handle_response_cancel,
        }
        
        handler = handlers.get(event_type, self.handle_unknown_event)
        await handler(websocket, event)
        
    async def handle_session_update(self, websocket: WebSocketServerProtocol, event: Dict[str, Any]):
        """Handle session.update event."""
        logger.info("Handling session.update")
        
        # Echo back the session configuration
        response = {
            "event_id": self.generate_event_id(),
            "type": "session.updated",
            "session": event.get("session", {})
        }
        await self.send_event(websocket, response)
        
    async def handle_audio_buffer_append(self, websocket: WebSocketServerProtocol, event: Dict[str, Any]):
        """Handle input_audio_buffer.append event."""
        logger.info("Handling input_audio_buffer.append")
        
        # Store the audio data in the client's buffer
        audio_data = event.get("audio", "")
        if audio_data:
            if websocket not in self.client_audio_buffers:
                self.client_audio_buffers[websocket] = []
            self.client_audio_buffers[websocket].append(audio_data)
            logger.debug(f"Appended audio data: {len(audio_data)} characters. Total chunks: {len(self.client_audio_buffers[websocket])}")
            
            # Check if this server supports streaming processing
            if hasattr(self, 'streaming_processors'):
                # Initialize streaming processor if not exists
                if websocket not in self.streaming_processors:
                    try:
                        from src.server.streaming_processor import StreamingAudioProcessor
                    except ImportError:
                        from .streaming_processor import StreamingAudioProcessor
                    
                    # Import streaming config
                    try:
                        from src.options.streaming_config import streaming_config
                    except ImportError:
                        from ..options.streaming_config import streaming_config
                    
                    # Check if server has streaming configuration
                    enable_partial_responses = getattr(self, 'enable_partial_responses', False)
                    self.streaming_processors[websocket] = StreamingAudioProcessor(
                        websocket, self, enable_partial_responses=enable_partial_responses,
                        config=streaming_config
                    )
                
                # Add chunk to streaming processor
                await self.streaming_processors[websocket].add_audio_chunk(audio_data)
        else:
            logger.warning("Received empty audio data in append event")
        
    async def handle_audio_buffer_commit(self, websocket: WebSocketServerProtocol, event: Dict[str, Any]):
        """Handle input_audio_buffer.commit event."""
        logger.info("Handling input_audio_buffer.commit")
        
        # Finalize streaming processor if exists
        if hasattr(self, 'streaming_processors') and websocket in self.streaming_processors:
            await self.streaming_processors[websocket].finalize()
        
        # Generate item_id for the committed audio
        item_id = f"item_{self.generate_event_id()}"
        
        # Send input_audio_buffer.committed event
        committed_event = {
            "event_id": self.generate_event_id(),
            "type": "input_audio_buffer.committed",
            "previous_item_id": None,
            "item_id": item_id
        }
        await self.send_event(websocket, committed_event)
        
        # Simulate speech detection end
        speech_stopped_event = {
            "event_id": self.generate_event_id(),
            "type": "input_audio_buffer.speech_stopped",
            "audio_end_ms": 1000,  # Placeholder
            "item_id": item_id
        }
        await self.send_event(websocket, speech_stopped_event)
        
        # Process the committed audio buffer (fallback for non-streaming)
        if not (hasattr(self, 'streaming_processors') and websocket in self.streaming_processors):
            await self.process_audio_and_respond(websocket, item_id)
        
    async def handle_audio_buffer_clear(self, websocket: WebSocketServerProtocol, event: Dict[str, Any]):
        """Handle input_audio_buffer.clear event."""
        logger.info("Handling input_audio_buffer.clear")
        
        # Clear the audio buffer for this client
        if websocket in self.client_audio_buffers:
            cleared_chunks = len(self.client_audio_buffers[websocket])
            self.client_audio_buffers[websocket] = []
            logger.debug(f"Cleared {cleared_chunks} audio chunks from buffer")
        
        response = {
            "event_id": self.generate_event_id(),
            "type": "input_audio_buffer.cleared"
        }
        await self.send_event(websocket, response)
        
    async def handle_conversation_item_create(self, websocket: WebSocketServerProtocol, event: Dict[str, Any]):
        """Handle conversation.item.create event."""
        logger.info("Handling conversation.item.create")
        
        item = event.get("item", {})
        item_id = item.get("id", f"item_{self.generate_event_id()}")
        
        response = {
            "event_id": self.generate_event_id(),
            "type": "conversation.item.created",
            "previous_item_id": event.get("previous_item_id"),
            "item": {
                "id": item_id,
                **item
            }
        }
        await self.send_event(websocket, response)
        
    async def handle_conversation_item_truncate(self, websocket: WebSocketServerProtocol, event: Dict[str, Any]):
        """Handle conversation.item.truncate event."""
        logger.info("Handling conversation.item.truncate")
        
        response = {
            "event_id": self.generate_event_id(),
            "type": "conversation.item.truncated",
            "item_id": event.get("item_id"),
            "content_index": event.get("content_index", 0),
            "audio_end_ms": event.get("audio_end_ms", 0)
        }
        await self.send_event(websocket, response)
        
    async def handle_conversation_item_delete(self, websocket: WebSocketServerProtocol, event: Dict[str, Any]):
        """Handle conversation.item.delete event."""
        logger.info("Handling conversation.item.delete")
        
        response = {
            "event_id": self.generate_event_id(),
            "type": "conversation.item.deleted",
            "item_id": event.get("item_id")
        }
        await self.send_event(websocket, response)
        
    async def handle_response_create(self, websocket: WebSocketServerProtocol, event: Dict[str, Any]):
        """Handle response.create event."""
        logger.info("Handling response.create")
        
        response_id = f"resp_{self.generate_event_id()}"
        
        # Send response.created event
        created_event = {
            "event_id": self.generate_event_id(),
            "type": "response.created",
            "response": {
                "id": response_id,
                "object": "realtime.response",
                "status": "in_progress",
                "status_details": None,
                "output": [],
                "usage": None
            }
        }
        await self.send_event(websocket, created_event)
        
        # TODO: Generate actual response using your LLM
        await self.generate_response(websocket, response_id)
        
    async def handle_response_cancel(self, websocket: WebSocketServerProtocol, event: Dict[str, Any]):
        """Handle response.cancel event."""
        logger.info("Handling response.cancel")
        
        response = {
            "event_id": self.generate_event_id(),
            "type": "response.cancelled"
        }
        await self.send_event(websocket, response)
        
    async def handle_unknown_event(self, websocket: WebSocketServerProtocol, event: Dict[str, Any]):
        """Handle unknown event types."""
        logger.warning(f"Unknown event type: {event.get('type')}")
        await self.send_error(websocket, "unknown_event", f"Unknown event type: {event.get('type')}")
        
    async def process_audio_and_respond(self, websocket: WebSocketServerProtocol, item_id: str):
        """
        Process audio input and generate response.
        This is where you'll integrate your ASR, LLM, and TTS pipeline.
        """
        logger.info("Processing audio and generating response")
        
        # Get the committed audio buffer
        audio_buffer = self.get_committed_audio_buffer(websocket)
        
        # TODO: Implement your processing pipeline here
        # 1. ASR: Convert audio to text
        # audio_bytes = base64.b64decode(audio_buffer) if audio_buffer else b''
        # text = your_asr_function(audio_bytes)
        
        # 2. LLM: Generate response text
        # response_text = your_llm_function(text)
        
        # 3. TTS: Convert response text to audio
        # audio_response = your_tts_function(response_text)
        
        # Log what we have
        if audio_buffer:
            logger.info(f"Processing audio buffer of length: {len(audio_buffer)} bytes")
        else:
            logger.warning("No audio buffer to process")
        
        # For now, just echo back a simple response
        response_id = f"resp_{self.generate_event_id()}"
        output_item_id = f"item_{self.generate_event_id()}"
        
        # Create response
        await self.send_event(websocket, {
            "event_id": self.generate_event_id(),
            "type": "response.created",
            "response": {
                "id": response_id,
                "object": "realtime.response",
                "status": "in_progress",
                "output": []
            }
        })
        
        # Add output item
        await self.send_event(websocket, {
            "event_id": self.generate_event_id(),
            "type": "response.output_item.added",
            "response_id": response_id,
            "output_index": 0,
            "item": {
                "id": output_item_id,
                "object": "realtime.item",
                "type": "message",
                "role": "assistant",
                "content": []
            }
        })
        
        # Simulate audio response
        await self.send_mock_audio_response(websocket, response_id, output_item_id)
        
        # Clear the buffer after processing
        self.clear_audio_buffer(websocket)
        
    async def send_mock_audio_response(self, websocket: WebSocketServerProtocol, response_id: str, item_id: str):
        """Send a mock audio response."""
        # Add audio content part
        await self.send_event(websocket, {
            "event_id": self.generate_event_id(),
            "type": "response.content_part.added",
            "response_id": response_id,
            "item_id": item_id,
            "output_index": 0,
            "content_index": 0,
            "part": {
                "type": "audio",
                "audio": ""
            }
        })
        
        # Send audio delta (mock)
        await self.send_event(websocket, {
            "event_id": self.generate_event_id(),
            "type": "response.audio.delta",
            "response_id": response_id,
            "item_id": item_id,
            "output_index": 0,
            "content_index": 0,
            "delta": "SGVsbG8gZnJvbSBzZXJ2ZXI="  # Base64 encoded "Hello from server"
        })
        
        # Send audio done
        await self.send_event(websocket, {
            "event_id": self.generate_event_id(),
            "type": "response.audio.done",
            "response_id": response_id,
            "item_id": item_id,
            "output_index": 0,
            "content_index": 0
        })
        
        # Send response done
        await self.send_event(websocket, {
            "event_id": self.generate_event_id(),
            "type": "response.done",
            "response": {
                "id": response_id,
                "object": "realtime.response",
                "status": "completed",
                "output": []
            }
        })
        
    async def generate_response(self, websocket: WebSocketServerProtocol, response_id: str):
        """Generate a complete response (placeholder for your logic)."""
        # This is where you'll implement your full response generation
        await self.send_mock_audio_response(websocket, response_id, f"item_{self.generate_event_id()}")
        
    async def send_session_created(self, websocket: WebSocketServerProtocol):
        """Send session.created event when client connects."""
        session_event = {
            "event_id": self.generate_event_id(),
            "type": "session.created",
            "session": {
                "id": f"sess_{self.generate_event_id()}",
                "object": "realtime.session",
                "model": "gpt-4o-realtime-preview",
                "modalities": ["text", "audio"],
                "instructions": "You are a helpful assistant.",
                "voice": "alloy",
                "input_audio_format": "pcm16",
                "output_audio_format": "pcm16",
                "input_audio_transcription": {"model": "whisper-1"},
                "turn_detection": {
                    "type": "server_vad",
                    "threshold": 0.5,
                    "prefix_padding_ms": 300,
                    "silence_duration_ms": 200
                },
                "tools": [],
                "tool_choice": "auto",
                "temperature": 0.8,
                "max_output_tokens": None
            }
        }
        await self.send_event(websocket, session_event)
        
    async def send_error(self, websocket: WebSocketServerProtocol, error_type: str, message: str):
        """Send error event to client."""
        error_event = {
            "event_id": self.generate_event_id(),
            "type": "error",
            "error": {
                "type": error_type,
                "code": error_type,
                "message": message,
                "param": None,
                "event_id": None
            }
        }
        await self.send_event(websocket, error_event)
        
    async def send_event(self, websocket: WebSocketServerProtocol, event: Dict[str, Any]):
        """Send event to client."""
        try:
            message = json.dumps(event)
            await websocket.send(message)
            logger.debug(f"Sent event: {event.get('type', 'unknown')}")
        except Exception as e:
            logger.error(f"Error sending event: {e}")
            
    def generate_event_id(self) -> str:
        """Generate unique event ID."""
        return str(uuid.uuid4())
    
    def get_committed_audio_buffer(self, websocket: WebSocketServerProtocol) -> bytes:
        """
        Get the complete audio buffer for a client and return as bytes.
        Combines all audio chunks and decodes from base64.
        """
        if websocket not in self.client_audio_buffers:
            logger.warning("No audio buffer found for client")
            return b''
        
        audio_chunks = self.client_audio_buffers[websocket]
        if not audio_chunks:
            logger.warning("Audio buffer is empty")
            return b''
        
        try:
            # Combine all base64 audio chunks
            combined_b64 = ''.join(audio_chunks)
            # Decode from base64 to bytes
            audio_bytes = base64.b64decode(combined_b64)
            logger.info(f"Retrieved audio buffer: {len(audio_chunks)} chunks, {len(audio_bytes)} bytes")
            return audio_bytes
        except Exception as e:
            logger.error(f"Error decoding audio buffer: {e}")
            return b''
    
    def get_committed_audio_buffer_b64(self, websocket: WebSocketServerProtocol) -> str:
        """
        Get the complete audio buffer for a client as base64 string.
        Combines all audio chunks.
        """
        if websocket not in self.client_audio_buffers:
            logger.warning("No audio buffer found for client")
            return ''
        
        audio_chunks = self.client_audio_buffers[websocket]
        if not audio_chunks:
            logger.warning("Audio buffer is empty")
            return ''
        
        # Combine all base64 audio chunks
        combined_b64 = ''.join(audio_chunks)
        logger.info(f"Retrieved audio buffer: {len(audio_chunks)} chunks, {len(combined_b64)} base64 characters")
        return combined_b64
    
    def clear_audio_buffer(self, websocket: WebSocketServerProtocol):
        """Clear the audio buffer for a specific client."""
        if websocket in self.client_audio_buffers:
            cleared_chunks = len(self.client_audio_buffers[websocket])
            self.client_audio_buffers[websocket] = []
            logger.debug(f"Cleared {cleared_chunks} audio chunks from buffer")
    
    def get_audio_buffer_info(self, websocket: WebSocketServerProtocol) -> Dict[str, Any]:
        """Get information about the current audio buffer state."""
        if websocket not in self.client_audio_buffers:
            return {"chunks": 0, "total_size": 0, "status": "no_buffer"}
        
        chunks = self.client_audio_buffers[websocket]
        total_size = sum(len(chunk) for chunk in chunks)
        
        return {
            "chunks": len(chunks),
            "total_size": total_size,
            "status": "ready" if chunks else "empty"
        }


# Example usage
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    
    server = RealtimeWebSocketServer(host="localhost", port=8765)
    
    try:
        server.start_server()
        print("Server started. Press Ctrl+C to stop.")
        
        # Keep the main thread alive
        import time
        while True:
            time.sleep(1)
            
    except KeyboardInterrupt:
        print("\nShutting down server...")
        server.stop_server()
