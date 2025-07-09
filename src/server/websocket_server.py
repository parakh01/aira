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

# Setup colored logging
try:
    from ..common.colored_logging import get_colored_logger
except ImportError:
    from src.common.colored_logging import get_colored_logger

logger = get_colored_logger(__name__)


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
        
        # CLIENT-SPECIFIC INFORMATION STORAGE
        self.client_sessions: Dict[WebSocketServerProtocol, Dict[str, Any]] = {}
        self.client_preferences: Dict[WebSocketServerProtocol, Dict[str, Any]] = {}
        self.client_metadata: Dict[WebSocketServerProtocol, Dict[str, Any]] = {}
        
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
        
        # Initialize client-specific information storage
        self.client_sessions[websocket] = {}
        self.client_preferences[websocket] = {}
        
        # Safely access request headers
        user_agent = "unknown"
        origin = "unknown"
        try:
            # Try different ways to access headers depending on websockets version
            if hasattr(websocket, 'request_headers'):
                user_agent = websocket.request_headers.get("User-Agent", "unknown")
                origin = websocket.request_headers.get("Origin", "unknown")
            elif hasattr(websocket, 'request') and hasattr(websocket.request, 'headers'):
                user_agent = websocket.request.headers.get("User-Agent", "unknown")
                origin = websocket.request.headers.get("Origin", "unknown")
            elif hasattr(websocket, 'extra_headers'):
                headers_dict = dict(websocket.extra_headers) if websocket.extra_headers else {}
                user_agent = headers_dict.get("User-Agent", "unknown")
                origin = headers_dict.get("Origin", "unknown")
        except Exception as e:
            logger.debug(f"Could not access request headers: {e}")
        
        self.client_metadata[websocket] = {
            "connection_time": datetime.now().isoformat(),
            "remote_address": str(websocket.remote_address),
            "session_id": self.generate_event_id(),
            "user_agent": user_agent,
            "origin": origin
        }
        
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
            # Clean up client-specific information
            if websocket in self.client_sessions:
                del self.client_sessions[websocket]
            if websocket in self.client_preferences:
                del self.client_preferences[websocket]
            if websocket in self.client_metadata:
                del self.client_metadata[websocket]
            # Clean up LLM instances for this client
            if hasattr(self, 'llm_instances'):
                llm_key = id(websocket)
                if llm_key in self.llm_instances:
                    del self.llm_instances[llm_key]
                    logger.debug(f"Cleaned up LLM instance for client {websocket.remote_address}")
            # Clean up input validators for this client  
            if hasattr(self, 'input_validators') and websocket in self.input_validators:
                del self.input_validators[websocket]
                logger.debug(f"Cleaned up input validator for client {websocket.remote_address}")
            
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
        
        # Parse and store client-specific session information
        session_data = event.get("session", {})
        
        # Initialize client session if not exists
        if websocket not in self.client_sessions:
            self.client_sessions[websocket] = {}
        
        # Update session data
        self.client_sessions[websocket].update(session_data)
        
        # Parse client-specific preferences from session data
        self._parse_client_preferences(websocket, session_data)
        
        # Log client information for debugging
        logger.info(f"Client {websocket.remote_address} session updated:")
        logger.info(f"  - Model: {session_data.get('model', 'default')}")
        logger.info(f"  - Voice: {session_data.get('voice', 'default')}")
        logger.info(f"  - Instructions: {session_data.get('instructions', 'default')}")
        logger.info(f"  - Temperature: {session_data.get('temperature', 0.8)}")

        # Log all client preferences for debugging
        logger.info(f"Client preferences: {json.dumps(self.client_preferences[websocket], indent=2)}")
        
        # Echo back the session configuration
        response = {
            "event_id": self.generate_event_id(),
            "type": "session.updated",
            "session": session_data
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
                    
                    # Get client-specific preferences
                    client_prefs = self.get_client_preferences(websocket)
                    
                    # Check if server has streaming configuration
                    enable_partial_responses = getattr(self, 'enable_partial_responses', False)
                    
                    # Create streaming processor with client-specific config
                    self.streaming_processors[websocket] = StreamingAudioProcessor(
                        websocket, self, 
                        enable_partial_responses=enable_partial_responses,
                        config=streaming_config,
                        client_preferences=client_prefs  # Pass client preferences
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
        
        # Get client-specific information
        client_prefs = self.get_client_preferences(websocket)
        client_metadata = self.get_client_metadata(websocket)
        
        logger.info(f"Processing audio for client {client_metadata.get('remote_address', 'unknown')}")
        logger.info(f"Client preferences: Model={client_prefs.get('model', 'default')}, "
                   f"Voice={client_prefs.get('voice', 'default')}, "
                   f"Temperature={client_prefs.get('temperature', 0.8)}")
        
        # Get the committed audio buffer
        audio_buffer = self.get_committed_audio_buffer(websocket)
        
        # TODO: Use client-specific preferences in your processing pipeline
        # 1. ASR: Convert audio to text (can use client's input_audio_format)
        # audio_format = client_prefs.get('input_audio_format', 'pcm16')
        # audio_bytes = base64.b64decode(audio_buffer) if audio_buffer else b''
        # text = your_asr_function(audio_bytes, format=audio_format)
        
        # 2. LLM: Generate response text (use client's model, temperature, instructions)
        # model = client_prefs.get('model', 'gpt-4.1-mini-2025-04-14')
        # temperature = client_prefs.get('temperature', 0.8)
        # instructions = client_prefs.get('instructions', 'You are a helpful assistant.')
        # response_text = your_llm_function(text, model=model, temperature=temperature, instructions=instructions)
        
        # 3. TTS: Convert response text to audio (use client's voice and output_audio_format)
        # voice = client_prefs.get('voice', 'alloy')
        # output_format = client_prefs.get('output_audio_format', 'pcm16')
        # audio_response = your_tts_function(response_text, voice=voice, format=output_format)
        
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
        
        # Simulate audio response using client preferences
        await self.send_mock_audio_response(websocket, response_id, output_item_id, client_prefs)
        
        # Clear the buffer after processing
        self.clear_audio_buffer(websocket)
        
    async def send_mock_audio_response(self, websocket: WebSocketServerProtocol, response_id: str, item_id: str, client_prefs: Dict[str, Any] = None):
        """Send a mock audio response using client-specific preferences."""
        if client_prefs is None:
            client_prefs = self.get_client_preferences(websocket)
            
        # Use client's preferred voice and format
        voice = client_prefs.get('voice', 'alloy')
        output_format = client_prefs.get('output_audio_format', 'pcm16')
        
        logger.info(f"Sending mock audio response with voice={voice}, format={output_format}")
        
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
        
        # Send audio delta (mock) - customize based on client preferences
        mock_response = f"Hello from server using {voice} voice"
        mock_audio_b64 = base64.b64encode(mock_response.encode()).decode()
        
        await self.send_event(websocket, {
            "event_id": self.generate_event_id(),
            "type": "response.audio.delta",
            "response_id": response_id,
            "item_id": item_id,
            "output_index": 0,
            "content_index": 0,
            "delta": mock_audio_b64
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
        # Get client preferences for response generation
        client_prefs = self.get_client_preferences(websocket)
        # This is where you'll implement your full response generation
        await self.send_mock_audio_response(websocket, response_id, f"item_{self.generate_event_id()}", client_prefs)
        
    async def send_session_created(self, websocket: WebSocketServerProtocol):
        """Send session.created event when client connects."""
        session_event = {
            "event_id": self.generate_event_id(),
            "type": "session.created",
            "session": {
                "id": f"sess_{self.generate_event_id()}",
                "object": "realtime.session",
                "model": "gpt-4.1-mini-2025-04-14",
                "modalities": ["text", "audio"],
                "instructions": "You are a helpful assistant.",
                "voice": "alloy",
                "input_audio_format": "pcm16",
                "output_audio_format": "pcm16",
                "input_audio_transcription": {"model": "gpt-4o-mini-transcribe"},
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
    
    def _parse_client_preferences(self, websocket: WebSocketServerProtocol, session_data: Dict[str, Any]):
        """Parse and store client-specific preferences from session data."""
        if websocket not in self.client_preferences:
            self.client_preferences[websocket] = {}
        
        preferences = self.client_preferences[websocket]
        
        # Extract and store various client preferences (including new identity fields)
        preferences.update({
            "model": session_data.get("model", "gpt-4.1-mini-2025-04-14"),
            "voice": session_data.get("voice", "alloy"),
            "instructions": session_data.get("instructions", "You are a helpful assistant."),
            "temperature": session_data.get("temperature", 0.8),
            "max_output_tokens": session_data.get("max_output_tokens"),
            "max_response_output_tokens": session_data.get("max_response_output_tokens"),
            "modalities": session_data.get("modalities", ["text", "audio"]),
            "input_audio_format": session_data.get("input_audio_format", "pcm16"),
            "output_audio_format": session_data.get("output_audio_format", "pcm16"),
            "turn_detection": session_data.get("turn_detection", {}),
            "tools": session_data.get("tools", []),
            "tool_choice": session_data.get("tool_choice", "auto"),
            "language": session_data.get("language", "en"),
            "asr_model": session_data.get("asr_model", "gpt-4o-mini-transcribe"),
            "speed": session_data.get("speed", 1.0),
            
            # CLIENT IDENTITY FIELDS
            "client_id": session_data.get("client_id"),
            "device_name": session_data.get("device_name"),
            "user_id": session_data.get("user_id"),
            "device_type": session_data.get("device_type"),
            "client_version": session_data.get("client_version"),
            "location": session_data.get("location"),
            "timezone": session_data.get("timezone"),
            "device_capabilities": session_data.get("device_capabilities", {})
        })
        
        # Log client identity if provided
        client_id = preferences.get("client_id")
        device_name = preferences.get("device_name")
        user_id = preferences.get("user_id")
        device_type = preferences.get("device_type")
        
        if any([client_id, device_name, user_id]):
            logger.info(f"🔍 Client Identity Registered:")
            logger.info(f"  📱 Client ID: {client_id}")
            logger.info(f"  🏠 Device Name: {device_name}")
            logger.info(f"  👤 User ID: {user_id}")
            logger.info(f"  🖥️  Device Type: {device_type}")
            logger.info(f"  📍 Location: {preferences.get('location')}")
            logger.info(f"  🌐 Remote Address: {websocket.remote_address}")
        else:
            logger.info(f"⚠️  Anonymous client connected: {websocket.remote_address}")
    
    def get_client_preferences(self, websocket: WebSocketServerProtocol) -> Dict[str, Any]:
        """Get stored preferences for a specific client."""
        return self.client_preferences.get(websocket, {})
    
    def get_client_metadata(self, websocket: WebSocketServerProtocol) -> Dict[str, Any]:
        """Get metadata for a specific client."""
        return self.client_metadata.get(websocket, {})
    
    def get_client_session(self, websocket: WebSocketServerProtocol) -> Dict[str, Any]:
        """Get session data for a specific client."""
        return self.client_sessions.get(websocket, {})
    

# Example usage
if __name__ == "__main__":
    # Setup colored logging
    try:
        from ..common.colored_logging import setup_colored_logging
    except ImportError:
        from src.common.colored_logging import setup_colored_logging
    
    setup_colored_logging(level=logging.INFO)
    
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
