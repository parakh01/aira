#!/usr/bin/env python3
"""
Example showing how to integrate ASR (Automatic Speech Recognition) with the WebSocket server.
This demonstrates how to use the get_committed_audio_buffer() method to process audio.
"""

import asyncio
import logging
import base64
import io
import os
import wave
from websocket_server import RealtimeWebSocketServer
from websockets.server import WebSocketServerProtocol
from typing import Dict, Any

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ASRIntegratedServer(RealtimeWebSocketServer):
    """
    Extended WebSocket server with ASR integration example.
    Shows how to process the committed audio buffer.
    """
    
    async def process_audio_and_respond(self, websocket: WebSocketServerProtocol, item_id: str):
        """
        Process audio input with ASR and generate response.
        This overrides the parent method to add real audio processing.
        """
        logger.info("Processing audio with ASR integration")
        
        # Get the committed audio buffer as bytes
        audio_bytes = self.get_committed_audio_buffer(websocket)
        
        if not audio_bytes:
            logger.warning("No audio data to process")
            return await super().process_audio_and_respond(websocket, item_id)
        
        # Get buffer info
        buffer_info = self.get_audio_buffer_info(websocket)
        logger.info(f"Audio buffer info: {buffer_info}")
        
        # Process the audio with your ASR system
        try:
            # Example: Save audio to file (for debugging)
            await self.save_audio_debug(audio_bytes, item_id)
            
            # TODO: Replace with your actual ASR processing
            transcribed_text = await self.process_with_asr(audio_bytes)
            
            # TODO: Process with your LLM
            response_text = await self.process_with_llm(transcribed_text)
            
            # TODO: Convert to audio with your TTS
            response_audio = await self.process_with_tts(response_text)
            
            # Send the response
            await self.send_audio_response(websocket, item_id, response_text, response_audio)
            
        except Exception as e:
            logger.error(f"Error processing audio: {e}")
            # Fall back to default behavior
            await super().process_audio_and_respond(websocket, item_id)
        finally:
            # Always clear the buffer after processing
            self.clear_audio_buffer(websocket)
    
    async def save_audio_debug(self, audio_bytes: bytes, item_id: str):
        """Save audio to file for debugging purposes."""
        try:
            os.makedirs("audio_files", exist_ok=True)  # Ensure directory exists
            filename = f"audio_files/debug_audio_{item_id}.wav"
            
            # Create a WAV file
            with wave.open(filename, 'wb') as wav_file:
                wav_file.setnchannels(1)  # Mono
                wav_file.setsampwidth(2)  # 16-bit
                wav_file.setframerate(24000)  # 24kHz (OpenAI Realtime API default)
                wav_file.writeframes(audio_bytes)
            
            logger.info(f"Saved debug audio to {filename} ({len(audio_bytes)} bytes)")
        except Exception as e:
            logger.error(f"Error saving debug audio: {e}")
    
    async def process_with_asr(self, audio_bytes: bytes) -> str:
        """
        Process audio with ASR (Speech-to-Text).
        Replace this with your actual ASR implementation.
        """
        logger.info(f"Processing {len(audio_bytes)} bytes with ASR")
        
        # TODO: Replace with your ASR system
        # Examples:
        # - OpenAI Whisper
        # - Google Speech-to-Text
        # - Azure Speech Services
        # - AssemblyAI
        # - etc.
        
        # Mock transcription for now
        transcribed_text = "Hello, this is a mock transcription of the audio input."
        logger.info(f"ASR result: {transcribed_text}")
        return transcribed_text
    
    async def process_with_llm(self, text: str) -> str:
        """
        Process transcribed text with LLM.
        Replace this with your actual LLM implementation.
        """
        logger.info(f"Processing text with LLM: {text}")
        
        # TODO: Replace with your LLM system
        # Examples:
        # - OpenAI GPT
        # - Anthropic Claude
        # - Local models (Llama, etc.)
        # - Azure OpenAI
        # - etc.
        
        # Mock response for now
        response_text = f"I heard you say: '{text}'. How can I help you today?"
        logger.info(f"LLM response: {response_text}")
        return response_text
    
    async def process_with_tts(self, text: str) -> bytes:
        """
        Convert text to speech with TTS.
        Replace this with your actual TTS implementation.
        """
        logger.info(f"Converting text to speech: {text}")
        
        # TODO: Replace with your TTS system
        # Examples:
        # - OpenAI TTS
        # - ElevenLabs
        # - Azure Speech Services
        # - Google Text-to-Speech
        # - Local TTS (Coqui, etc.)
        
        # Mock audio for now (silence)
        sample_rate = 24000
        duration_seconds = 2
        samples = sample_rate * duration_seconds
        mock_audio = b'\x00' * (samples * 2)  # 16-bit silence
        # import numpy as np
        # # Generate a 440 Hz sine wave (A4 note)
        # frequency = 440  # Hz
        # t = np.linspace(0, duration_seconds, int(sample_rate * duration_seconds), endpoint=False)
        # audio_data = (0.2 * np.sin(2 * np.pi * frequency * t)).astype(np.float32)

        # # Convert float32 to 16-bit PCM
        # audio_int16 = np.int16(audio_data * 32767)
        # mock_audio = audio_int16.tobytes()
        
        logger.info(f"Generated TTS audio: {len(mock_audio)} bytes")
        return mock_audio
    
    async def send_audio_response(self, websocket: WebSocketServerProtocol, item_id: str, text: str, audio_bytes: bytes):
        """Send a response with both text and audio."""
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
        
        # Send audio response
        await self.send_real_audio_response(websocket, response_id, output_item_id, audio_bytes, text)
    
    async def send_real_audio_response(self, websocket: WebSocketServerProtocol, response_id: str, item_id: str, audio_bytes: bytes, transcript: str = ""):
        """Send real audio response instead of mock."""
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
        
        # Send audio in chunks (streaming)
        chunk_size = 1024  # Send 1KB chunks
        for i in range(0, len(audio_bytes), chunk_size):
            chunk = audio_bytes[i:i + chunk_size]
            encoded_chunk = base64.b64encode(chunk).decode()
            
            await self.send_event(websocket, {
                "event_id": self.generate_event_id(),
                "type": "response.audio.delta",
                "response_id": response_id,
                "item_id": item_id,
                "output_index": 0,
                "content_index": 0,
                "delta": encoded_chunk
            })
        
        # Send transcript if available
        if transcript:
            await self.send_event(websocket, {
                "event_id": self.generate_event_id(),
                "type": "response.audio.transcript.delta",
                "response_id": response_id,
                "item_id": item_id,
                "output_index": 0,
                "content_index": 0,
                "delta": transcript
            })
            
            await self.send_event(websocket, {
                "event_id": self.generate_event_id(),
                "type": "response.audio.transcript.done",
                "response_id": response_id,
                "item_id": item_id,
                "output_index": 0,
                "content_index": 0,
                "transcript": transcript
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


def main():
    """Run the ASR integrated server."""
    print("🎤 Starting ASR Integrated WebSocket Server")
    print("=" * 40)
    print("This server demonstrates how to:")
    print("• Get committed audio buffer")
    print("• Process audio with ASR")
    print("• Generate responses with LLM")
    print("• Convert responses to audio with TTS")
    print("• Send real audio responses")
    print()
    print("The server will save debug audio files as:")
    print("  debug_audio_<item_id>.wav")
    print()
    print("Press Ctrl+C to stop...")
    print("=" * 40)
    
    # Create and start the ASR integrated server
    server = ASRIntegratedServer(host="localhost", port=8765)
    
    try:
        server.start_server()
        
        # Keep running
        import time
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
