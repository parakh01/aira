"""
Streaming Audio Processor for real-time audio processing with low latency.
"""

import asyncio
import base64
import logging
import time

try:
    from src.options.streaming_config import streaming_config, StreamingConfig
    from src.common.colored_logging import get_colored_logger
except ImportError:
    from ..options.streaming_config import streaming_config, StreamingConfig
    try:
        from ..common.colored_logging import get_colored_logger
    except ImportError:
        def get_colored_logger(name, level=None):
            return logging.getLogger(name)

logger = get_colored_logger(__name__)


class StreamingAudioProcessor:
    """
    Processes streaming audio chunks in real-time for lower latency.
    """
    
    def __init__(self, websocket, server, sample_rate=24000, enable_partial_responses=False, config=None, client_preferences=None):
        self.websocket = websocket
        self.server = server
        self.sample_rate = sample_rate
        self.audio_chunks = []
        self.total_audio_bytes = 0
        self.last_process_time = 0
        
        # Store client-specific preferences
        self.client_preferences = client_preferences or {}
        
        # Use provided config or default
        self.config = config or streaming_config
        self.processing_interval = self.config.processing_interval  # Use config instead of hardcoded value
        
        self.is_processing = False
        self.enable_partial_responses = enable_partial_responses  # Control whether to generate responses while speaking
        self.enable_partial_processing = False  # Disable partial processing, only process full audio
        self.last_transcription = ""  # Track transcription changes to avoid duplicates
        self.start_time = time.time()  # Track session start time for latency monitoring
        self.processing_count = 0      # Track number of processing cycles
        self.speech_in_progress = False  # Track if speech is currently in progress
        
        # Log client preferences for debugging
        if self.client_preferences:
            logger.info(f"StreamingAudioProcessor initialized with client preferences:")
            logger.info(f"  - Model: {self.client_preferences.get('model', 'default')}")
            logger.info(f"  - Voice: {self.client_preferences.get('voice', 'default')}")
            logger.info(f"  - Input format: {self.client_preferences.get('input_audio_format', 'pcm16')}")
            logger.info(f"  - Output format: {self.client_preferences.get('output_audio_format', 'pcm16')}")
            custom_prefs = self.client_preferences.get('custom', {})
            if custom_prefs:
                logger.info(f"  - Custom preferences: {custom_prefs}")
    
    def _method_accepts_client_prefs(self, method):
        """Check if a method accepts client_preferences parameter."""
        import inspect
        try:
            sig = inspect.signature(method)
            return 'client_preferences' in sig.parameters
        except Exception as e:
            logger.debug(f"Could not inspect method signature: {e}")
            return False
        
    async def add_audio_chunk(self, audio_chunk: str):
        """Add new audio chunk and accumulate for full audio processing only."""
        self.audio_chunks.append(audio_chunk)
        self.speech_in_progress = True
        
        # Decode to get byte length for monitoring only
        try:
            audio_bytes = base64.b64decode(audio_chunk)
            self.total_audio_bytes += len(audio_bytes)
            
            # Calculate duration for monitoring
            duration_seconds = self.total_audio_bytes / (self.sample_rate * 2)  # 16-bit = 2 bytes per sample
            
            # Log streaming progress without processing - only accumulate
            if len(self.audio_chunks) % 20 == 0:  # Log every 20 chunks to reduce noise
                logger.info(f"📡 Streaming audio accumulation: {len(self.audio_chunks)} chunks, {duration_seconds:.1f}s total")
            
            # NO PARTIAL PROCESSING - Only accumulate until finalize() is called
                
        except Exception as e:
            logger.error(f"Error processing audio chunk: {e}")
    
    async def _process_partial_audio(self):
        """Process accumulated audio chunks."""
        if self.is_processing or not self.audio_chunks:
            return
            
        self.is_processing = True
        process_start_time = time.time()
        
        try:
            # Combine all chunks from current position
            combined_b64 = ''.join(self.audio_chunks)
            audio_bytes = base64.b64decode(combined_b64)
            
            duration = len(audio_bytes) / (self.sample_rate * 2)
            self.processing_count += 1
            
            logger.info(f"🎵 Processing partial audio #{self.processing_count}: {len(audio_bytes)} bytes ({duration:.1f}s)")
            
            # Send incremental transcription while user is speaking
            if hasattr(self.server, 'process_with_asr'):
                asr_start_time = time.time()
                
                # Pass client preferences to ASR if the method supports it
                if self._method_accepts_client_prefs(self.server.process_with_asr):
                    text = await self.server.process_with_asr(audio_bytes, client_preferences=self.client_preferences)
                else:
                    text = await self.server.process_with_asr(audio_bytes)
                    
                asr_latency = time.time() - asr_start_time
                
                if text.strip() and text != self.last_transcription:
                    # Send partial transcription to client for immediate feedback
                    await self._send_partial_transcription(text)
                    self.last_transcription = text
                    
                    transcription_latency = time.time() - process_start_time
                    logger.info(f"⚡ ASR latency: {asr_latency:.2f}s, Total transcription latency: {transcription_latency:.2f}s")
                    
                    # Generate partial response only if enabled (to avoid interrupting user)
                    if self.enable_partial_responses and hasattr(self.server, 'process_with_llm'):
                        llm_start_time = time.time()
                        
                        # Pass client preferences to LLM if the method supports it
                        if self._method_accepts_client_prefs(self.server.process_with_llm):
                            response_text = await self.server.process_with_llm(f"Based on partial input: {text}", client_preferences=self.client_preferences)
                        else:
                            response_text = await self.server.process_with_llm(f"Based on partial input: {text}")
                            
                        llm_latency = time.time() - llm_start_time
                        
                        # Generate and stream TTS for partial response
                        if response_text.strip() and hasattr(self.server, 'process_with_tts'):
                            tts_start_time = time.time()
                            
                            # Pass client preferences to TTS if the method supports it
                            if self._method_accepts_client_prefs(self.server.process_with_tts):
                                audio_response = await self.server.process_with_tts(response_text, client_preferences=self.client_preferences)
                            else:
                                audio_response = await self.server.process_with_tts(response_text)
                                
                            tts_latency = time.time() - tts_start_time
                            
                            if hasattr(self.server, 'send_streaming_audio_response'):
                                await self.server.send_streaming_audio_response(
                                    self.websocket, 
                                    f"stream_{self.server.generate_event_id()}", 
                                    f"item_{self.server.generate_event_id()}", 
                                    audio_response, 
                                    response_text
                                )
                            
                            total_response_latency = time.time() - process_start_time
                            logger.info(f"⚡ Response latencies - LLM: {llm_latency:.2f}s, TTS: {tts_latency:.2f}s, Total: {total_response_latency:.2f}s")
            
            self.last_process_time = duration
            
        except Exception as e:
            logger.error(f"Error in partial audio processing: {e}")
        finally:
            self.is_processing = False
            processing_duration = time.time() - process_start_time
            logger.debug(f"🔄 Processing cycle {self.processing_count} completed in {processing_duration:.2f}s")

    async def _send_partial_transcription(self, text: str):
        """Send partial transcription to client for real-time feedback."""
        try:
            # Send conversation item created event with partial transcription
            item_id = f"item_{self.server.generate_event_id()}"
            
            await self.server.send_event(self.websocket, {
                "event_id": self.server.generate_event_id(),
                "type": "conversation.item.created",
                "previous_item_id": None,
                "item": {
                    "id": item_id,
                    "object": "realtime.item",
                    "type": "message",
                    "status": "in_progress",
                    "role": "user",
                    "content": [{
                        "type": "input_text",
                        "text": text
                    }]
                }
            })
            
            # Send input audio transcription completed event
            await self.server.send_event(self.websocket, {
                "event_id": self.server.generate_event_id(),
                "type": "conversation.item.input_audio_transcription.completed",
                "item_id": item_id,
                "content_index": 0,
                "transcript": text
            })
            
            logger.info(f"📝 Sent partial transcription: '{text[:50]}...'")
            
        except Exception as e:
            logger.error(f"Error sending partial transcription: {e}")
    
    async def finalize(self):
        """Process the complete accumulated audio when speech ends."""
        if not self.audio_chunks:
            logger.warning("No audio chunks to process")
            return
            
        self.speech_in_progress = False
        
        if self.is_processing:
            logger.warning("Already processing, skipping finalization")
            return
            
        self.is_processing = True
        process_start_time = time.time()
        
        try:
            # Combine all accumulated audio chunks into complete audio
            combined_b64 = ''.join(self.audio_chunks)
            audio_bytes = base64.b64decode(combined_b64)
            
            duration = len(audio_bytes) / (self.sample_rate * 2)
            session_duration = time.time() - self.start_time
            
            logger.info(f"🎤 Processing complete audio input:")
            logger.info(f"   📊 Audio duration: {duration:.2f}s")
            logger.info(f"   📡 Total chunks received: {len(self.audio_chunks)}")
            logger.info(f"   📏 Total audio bytes: {len(audio_bytes)}")
            logger.info(f"   ⏱️ Session duration: {session_duration:.2f}s")
            
            # Process complete audio with ASR
            if hasattr(self.server, 'process_with_asr'):
                logger.info("🔤 Starting ASR processing for complete audio...")
                asr_start_time = time.time()
                
                # # Pass client preferences to ASR if the method supports it #REVERTBACK
                if self._method_accepts_client_prefs(self.server.process_with_asr):
                    logger.debug("Passing client preferences to ASR")
                    transcribed_text = await self.server.process_with_asr(audio_bytes, client_preferences=self.client_preferences)
                else:
                    transcribed_text = await self.server.process_with_asr(audio_bytes)

                # transcribed_text = "Demo text from ASR"  # Placeholder for actual ASR processing
                    
                asr_latency = time.time() - asr_start_time
                
                if transcribed_text.strip():
                    logger.info(f"✅ ASR completed: '{transcribed_text}'")
                    logger.info(f"⚡ ASR processing time: {asr_latency:.2f}s")
                    
                    # Send final transcription to client 
                    # TODO check if we are using the text in client, if not, handle this
                    await self._send_final_transcription(transcribed_text)
                    
                    # Process with LLM
                    if hasattr(self.server, 'process_with_llm'):
                        logger.info("🧠 Starting LLM processing...")
                        llm_start_time = time.time()
                        
                        # Pass client preferences to LLM if the method supports it #REVERTBACK
                        if self._method_accepts_client_prefs(self.server.process_with_llm):
                            logger.debug("Passing client preferences to LLM")
                            response_text = await self.server.process_with_llm(transcribed_text, client_preferences=self.client_preferences, websocket=self.websocket)
                        else:
                            response_text = await self.server.process_with_llm(transcribed_text)
                            
                        llm_latency = time.time() - llm_start_time
                        # response_text = "Demo response from LLM"  # Placeholder for actual LLM processing
                        
                        if response_text.strip():
                            logger.info(f"✅ LLM response: '{response_text}'")
                            logger.info(f"⚡ LLM processing time: {llm_latency:.2f}s")
                            
                            # Process with TTS
                            if hasattr(self.server, 'process_with_tts'):
                                logger.info("🔊 Starting TTS processing...")
                                tts_start_time = time.time()
                                
                                # Check if streaming TTS is enabled and available
                                use_streaming_tts = (
                                    self.config.tts_streaming and 
                                    hasattr(self.server, 'process_with_streaming_tts')
                                )
                                
                                if use_streaming_tts:
                                    logger.info("🎵 Using streaming TTS for lower latency")
                                    
                                    # Generate response and item IDs
                                    response_id = f"final_{self.server.generate_event_id()}"
                                    item_id = f"item_{self.server.generate_event_id()}"
                                    
                                    # Create response
                                    await self.server.send_event(self.websocket, {
                                        "event_id": self.server.generate_event_id(),
                                        "type": "response.created",
                                        "response": {
                                            "id": response_id,
                                            "object": "realtime.response",
                                            "status": "in_progress",
                                            "output": []
                                        }
                                    })
                                    
                                    # Add output item
                                    await self.server.send_event(self.websocket, {
                                        "event_id": self.server.generate_event_id(),
                                        "type": "response.output_item.added",
                                        "response_id": response_id,
                                        "output_index": 0,
                                        "item": {
                                            "id": item_id,
                                            "object": "realtime.item",
                                            "type": "message",
                                            "role": "assistant",
                                            "content": []
                                        }
                                    })
                                    
                                    # Use streaming TTS
                                    await self.server.process_with_streaming_tts(
                                        response_text,
                                        self.websocket,
                                        response_id,
                                        item_id,
                                        self.client_preferences
                                    )
                                    
                                    # Finish response
                                    await self.server.send_event(self.websocket, {
                                        "event_id": self.server.generate_event_id(),
                                        "type": "response.done",
                                        "response": {
                                            "id": response_id,
                                            "object": "realtime.response",
                                            "status": "completed",
                                            "output": []
                                        }
                                    })
                                    
                                    tts_latency = time.time() - tts_start_time
                                    logger.info(f"✅ Streaming TTS completed")
                                    logger.info(f"⚡ TTS processing time: {tts_latency:.2f}s")
                                    
                                else:
                                    # Use traditional TTS
                                    logger.info("🔊 Using traditional TTS")
                                    
                                    # Pass client preferences to TTS if the method supports it
                                    if self._method_accepts_client_prefs(self.server.process_with_tts):
                                        logger.debug("Passing client preferences to TTS")
                                        audio_response = await self.server.process_with_tts(response_text, client_preferences=self.client_preferences)
                                    else:
                                        audio_response = await self.server.process_with_tts(response_text)
                                        
                                    tts_latency = time.time() - tts_start_time
                                    
                                    if audio_response and len(audio_response) > 0:
                                        logger.info(f"✅ TTS completed: {len(audio_response)} bytes")
                                        logger.info(f"⚡ TTS processing time: {tts_latency:.2f}s")
                                        
                                        # Send complete streaming response
                                        if hasattr(self.server, 'send_streaming_audio_response'):
                                            await self.server.send_streaming_audio_response(
                                                self.websocket,
                                                f"final_{self.server.generate_event_id()}",
                                                f"item_{self.server.generate_event_id()}",
                                                audio_response,
                                                response_text
                                            )
                                    else:
                                        logger.warning("TTS returned empty response")
                                
                                total_latency = time.time() - process_start_time
                                logger.info(f"🎯 Total processing pipeline completed:")
                                logger.info(f"   ⚡ ASR: {asr_latency:.2f}s")
                                logger.info(f"   ⚡ LLM: {llm_latency:.2f}s") 
                                logger.info(f"   ⚡ TTS: {tts_latency:.2f}s")
                                logger.info(f"   ⚡ Total: {total_latency:.2f}s")
                            else:
                                logger.warning("TTS processing not available")
                        else:
                            logger.warning("LLM returned empty response")
                    else:
                        logger.warning("LLM processing not available")
                else:
                    logger.warning("ASR returned empty transcription")
            else:
                logger.warning("ASR processing not available")
                
        except Exception as e:
            logger.error(f"Error in complete audio processing: {e}")
            import traceback
            logger.error(f"Traceback: {traceback.format_exc()}")
        finally:
            self.is_processing = False
            # Clear accumulated chunks after processing
            self.audio_chunks.clear()
            self.total_audio_bytes = 0
            self.last_transcription = ""
            processing_duration = time.time() - process_start_time
            logger.info(f"🧹 Audio processing finalized in {processing_duration:.2f}s")

    async def _send_final_transcription(self, text: str):
        """Send final transcription to client."""
        try:
            item_id = f"item_{self.server.generate_event_id()}"
            
            # Send conversation item created event with final transcription
            await self.server.send_event(self.websocket, {
                "event_id": self.server.generate_event_id(),
                "type": "conversation.item.created",
                "previous_item_id": None,
                "item": {
                    "id": item_id,
                    "object": "realtime.item",
                    "type": "message",
                    "status": "completed",
                    "role": "user",
                    "content": [{
                        "type": "input_text", 
                        "text": text
                    }]
                }
            })
            
            # Send input audio transcription completed event
            await self.server.send_event(self.websocket, {
                "event_id": self.server.generate_event_id(),
                "type": "conversation.item.input_audio_transcription.completed",
                "item_id": item_id,
                "content_index": 0,
                "transcript": text
            })
            
            logger.info(f"📝 Sent final transcription: '{text}'")
            
        except Exception as e:
            logger.error(f"Error sending final transcription: {e}")
