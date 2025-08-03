#!/usr/bin/env python3
"""
Direct Client Event Handler
==========================

Event handler for the direct AI client that manages real-time interactions,
interruptions, and state management similar to the main_client's realtime events.
"""

import asyncio
import threading
import time
import logging
from abc import ABC, abstractmethod
from typing import Optional, Dict, Any

from direct_events import (
    EventBase, SpeechStartedEvent, SpeechEndedEvent, ProcessingStartedEvent,
    ProcessingCompletedEvent, ResponseAudioStartedEvent, ResponseAudioCompletedEvent,
    InterruptionEvent, ErrorEvent, StateChangedEvent, ClientState
)

try:
    from src.common.colored_logging import get_colored_logger
except ImportError:
    def get_colored_logger(name, level=None):
        return logging.getLogger(name)

logger = get_colored_logger(__name__)

class DirectEventHandler(ABC):
    """Abstract base class for handling direct client events."""
    
    @abstractmethod
    def on_speech_started(self, event: SpeechStartedEvent) -> None:
        """Handle speech started event."""
        pass
    
    @abstractmethod
    def on_speech_ended(self, event: SpeechEndedEvent) -> None:
        """Handle speech ended event."""
        pass
    
    @abstractmethod
    def on_processing_started(self, event: ProcessingStartedEvent) -> None:
        """Handle processing started event."""
        pass
    
    @abstractmethod
    def on_processing_completed(self, event: ProcessingCompletedEvent) -> None:
        """Handle processing completed event."""
        pass
    
    @abstractmethod
    def on_response_audio_started(self, event: ResponseAudioStartedEvent) -> None:
        """Handle response audio started event."""
        pass
    
    @abstractmethod
    def on_response_audio_completed(self, event: ResponseAudioCompletedEvent) -> None:
        """Handle response audio completed event."""
        pass
    
    @abstractmethod
    def on_interruption(self, event: InterruptionEvent) -> None:
        """Handle interruption event."""
        pass
    
    @abstractmethod
    def on_error(self, event: ErrorEvent) -> None:
        """Handle error event."""
        pass
    
    @abstractmethod
    def on_state_changed(self, event: StateChangedEvent) -> None:
        """Handle state changed event."""
        pass

class InterruptibleDirectEventHandler(DirectEventHandler):
    """
    Event handler that supports interruption handling similar to main_client.
    """
    
    def __init__(self, ai_client, audio_player, audio_config: Dict[str, Any]):
        self.ai_client = ai_client
        self.audio_player = audio_player
        self.audio_config = audio_config
        self.current_state = ClientState.IDLE
        self.lock = threading.Lock()
        
        # Audio processing state
        self.is_processing = False
        self.is_playing_response = False
        self.current_processing_task = None
        self.interruption_requested = False
        
        # Audio playback tracking for interruption support
        self._audio_is_actively_playing = False  # Set by echo cancellation callback
        
        # Audio buffer and interruption handling
        self.audio_buffer = bytearray()
        self.is_speaking = False
        self.response_start_time = None
        
        logger.info("🎛️ Interruptible Direct Event Handler initialized")
    
    def _change_state(self, new_state: ClientState, reason: str = ""):
        """Change client state and emit state change event."""
        with self.lock:
            old_state = self.current_state
            if old_state != new_state:
                self.current_state = new_state
                event = StateChangedEvent(old_state=old_state, new_state=new_state, reason=reason)
                self.on_state_changed(event)
    
    def _is_busy(self) -> bool:
        """Check if client is busy (processing or speaking)."""
        return self.is_processing or self.is_playing_response
    
    def request_interruption(self) -> bool:
        """
        Request interruption of current activity.
        Returns True if interruption was initiated.
        """
        with self.lock:
            if not self._is_busy():
                logger.debug("No interruption needed - client is idle")
                return False
            
            logger.info("🛑 Interruption requested")
            self.interruption_requested = True
            
            # Store state for event
            was_speaking = self.is_playing_response
            was_processing = self.is_processing
            
            # Stop current audio playback
            if self.is_playing_response:
                logger.info("🔇 Stopping response audio playback")
                if self.audio_player:
                    self.audio_player.clear_buffer_completely()
                self.is_playing_response = False
                
                # CRITICAL FIX: Reset VAD state after interruption to prevent stuck speech detection
                # This helps the VAD recognize that the interruption speech should end normally
                logger.debug("🔄 Resetting VAD state after playback interruption")
                try:
                    # Access the audio capture through the AI client if available
                    if hasattr(self.ai_client, '_audio_capture') and self.ai_client._audio_capture:
                        if hasattr(self.ai_client._audio_capture, 'vad') and self.ai_client._audio_capture.vad:
                            # Reset VAD counters to help it end speech detection properly
                            vad = self.ai_client._audio_capture.vad
                            logger.debug(f"VAD state before reset: speech={vad.is_speech}, speech_counter={getattr(vad, 'speech_counter', 0)}, silence_counter={getattr(vad, 'silence_counter', 0)}")
                            # Don't force end speech, just reset counters to help natural ending
                            if hasattr(vad, 'silence_counter'):
                                vad.silence_counter = 0  # Reset to start counting silence fresh
                            logger.debug("VAD silence counter reset to help speech end naturally")
                except Exception as e:
                    logger.debug(f"Could not reset VAD state: {e}")
                
            # Cancel current processing if possible
            if self.is_processing and self.current_processing_task:
                logger.info("⏹️ Cancelling current processing")
                try:
                    if (self.current_processing_task and 
                        hasattr(self.current_processing_task, 'done') and 
                        not self.current_processing_task.done()):
                        self.current_processing_task.cancel()
                except Exception as e:
                    logger.debug(f"Error cancelling task: {e}")
            elif self.is_processing:
                logger.info("⏹️ Processing active but no task reference - forcing stop")
                # Force reset processing state if no task reference
                self.is_processing = False
                
            # Reset states
            self.is_processing = False
            self.current_processing_task = None
        
        # Emit interruption event outside the lock to avoid deadlock
        event = InterruptionEvent(
            was_speaking=was_speaking,
            was_processing=was_processing
        )
        self.on_interruption(event)
        
        # CRITICAL FIX: Reset VAD state after interruption to stop stuck speech detection
        # This forces the speech session to end after successful interruption
        try:
            # Access audio capture through the ai_client if it has a reference
            if hasattr(self.ai_client, '_audio_capture_handler'):
                capture_handler = self.ai_client._audio_capture_handler
                if hasattr(capture_handler, '_audio_capture') and capture_handler._audio_capture:
                    if hasattr(capture_handler._audio_capture, 'vad'):
                        logger.info("🔄 Resetting VAD state after interruption")
                        capture_handler._audio_capture.vad.reset()
                        # Also force speech end event if handler is still in speaking mode
                        if hasattr(capture_handler, 'is_speaking') and capture_handler.is_speaking:
                            logger.info("🛑 Forcing speech end after interruption")
                            capture_handler.on_speech_end()
        except Exception as e:
            logger.debug(f"Could not reset VAD after interruption: {e}")
        
        return True
    
    async def process_speech_with_interruption_support(self, audio_data: bytes) -> Optional[bytes]:
        """
        Process speech with support for interruption.
        """
        processing_start_time = time.time()
        
        with self.lock:
            self.is_processing = True
            self.interruption_requested = False
        
        # Emit processing started event
        event = ProcessingStartedEvent(audio_data_size=len(audio_data))
        self.on_processing_started(event)
        
        try:
            # Create cancellable task for processing
            self.current_processing_task = asyncio.create_task(
                self.ai_client.process_complete_interaction(audio_data)
            )
            
            # Wait for processing with interruption checks
            response_audio = await self._wait_for_processing_with_interruption()
            
            processing_time = (time.time() - processing_start_time) * 1000
            
            # Emit processing completed event
            event = ProcessingCompletedEvent(
                processing_time_ms=processing_time
            )
            self.on_processing_completed(event)
            
            return response_audio
            
        except asyncio.CancelledError:
            logger.info("🚫 Processing was interrupted")
            return None
        except Exception as e:
            error_event = ErrorEvent(
                error_type="processing_error",
                error_message=str(e),
                context={"audio_data_size": len(audio_data)}
            )
            self.on_error(error_event)
            return None
        finally:
            with self.lock:
                self.is_processing = False
                self.current_processing_task = None
    
    async def _wait_for_processing_with_interruption(self) -> Optional[bytes]:
        """Wait for processing completion while checking for interruptions."""
        check_interval = 0.01  # Check every 10ms
        
        while (self.current_processing_task and 
               not self.current_processing_task.done()):
            # Check for interruption request
            if self.interruption_requested:
                logger.info("🛑 Processing interrupted by user")
                try:
                    if (self.current_processing_task and 
                        not self.current_processing_task.done()):
                        self.current_processing_task.cancel()
                        # Wait briefly for cancellation to complete
                        await asyncio.sleep(0.01)
                except Exception as e:
                    logger.debug(f"Error during task cancellation: {e}")
                return None
                
            await asyncio.sleep(check_interval)
        
        try:
            if self.current_processing_task:
                return await self.current_processing_task
            else:
                logger.warning("Processing task became None during execution")
                return None
        except asyncio.CancelledError:
            logger.info("🚫 Processing task was cancelled")
            return None
    
    def start_response_playback(self, audio_data: bytes):
        """Start response audio playback with interruption support."""
        with self.lock:
            self.is_playing_response = True
            self.response_start_time = time.time()
        
        # Emit response audio started event
        event = ResponseAudioStartedEvent(audio_data_size=len(audio_data))
        self.on_response_audio_started(event)
        
        # Play audio
        self.audio_player.enqueue_audio_data(audio_data)
        
        # Monitor playback completion in a separate thread
        threading.Thread(
            target=self._monitor_playback_completion,
            daemon=True
        ).start()
    
    def _monitor_playback_completion(self):
        """Monitor when audio playback completes."""
        # Wait for playback to complete or be interrupted
        start_time = time.time()
        max_wait_time = 30.0  # Maximum wait time to prevent infinite loops
        
        logger.debug("Started monitoring playback completion")
        
        # Initial delay to let playback start
        time.sleep(0.1)
        
        while (self.is_playing_response and 
               not self.interruption_requested and 
               (time.time() - start_time) < max_wait_time):
            
            # Check both audio player state and echo cancellation callback state
            try:
                audio_player_playing = self.audio_player.is_audio_playing()
                
                # Also check the echo cancellation callback state
                with self.lock:
                    echo_callback_playing = self._audio_is_actively_playing
                
                # Audio is considered done if both indicators show it's not playing
                is_playing = audio_player_playing or echo_callback_playing
                
                if not is_playing:
                    logger.debug("Audio playback finished (both indicators show not playing)")
                    # Give a small buffer to ensure audio is really done
                    time.sleep(0.1)
                    
                    # Double-check to avoid race conditions
                    audio_player_playing = self.audio_player.is_audio_playing()
                    with self.lock:
                        echo_callback_playing = self._audio_is_actively_playing
                    
                    if not (audio_player_playing or echo_callback_playing):
                        break
                        
            except Exception as e:
                logger.error(f"Error checking audio player status: {e}")
                break
                
            time.sleep(0.05)  # Check every 50ms
        
        playback_time = (time.time() - start_time) * 1000
        
        # Check final state and trigger completion event if needed
        completion_event = None
        with self.lock:
            was_interrupted = self.interruption_requested
            was_timeout = (time.time() - start_time) >= max_wait_time
            
            if self.is_playing_response:
                self.is_playing_response = False
                
                if not was_interrupted and not was_timeout:
                    # Normal completion - prepare event to send outside lock
                    completion_event = ResponseAudioCompletedEvent(playback_time_ms=playback_time)
                    logger.debug(f"Playback completed normally after {playback_time:.0f}ms")
                else:
                    logger.debug(f"Playback stopped (interrupted: {was_interrupted}, timeout: {was_timeout}) after {playback_time:.0f}ms")
            else:
                logger.debug(f"Playback monitoring ended - already stopped after {playback_time:.0f}ms")
        
        # Send completion event outside of lock to avoid deadlock
        if completion_event:
            self.on_response_audio_completed(completion_event)
    
    # Default implementations of abstract methods
    def on_speech_started(self, event: SpeechStartedEvent) -> None:
        logger.info("🎤 Speech started")
        self._change_state(ClientState.LISTENING, "user_speech_detected")
        
        # Check for interruption
        if self._is_busy():
            logger.info("🛑 Client is busy, requesting interruption")
            self.request_interruption()
        else:
            logger.debug("Client is idle, ready for new speech")
    
    def on_speech_ended(self, event: SpeechEndedEvent) -> None:
        logger.info(f"🎤 Speech ended (duration: {event.duration_ms:.0f}ms)")
        self._change_state(ClientState.PROCESSING, "user_speech_completed")
    
    def on_processing_started(self, event: ProcessingStartedEvent) -> None:
        logger.info(f"🔄 Processing started (audio size: {event.audio_data_size} bytes)")
        self._change_state(ClientState.PROCESSING, "ai_processing_started")
    
    def on_processing_completed(self, event: ProcessingCompletedEvent) -> None:
        logger.info(f"✅ Processing completed (time: {event.processing_time_ms:.0f}ms)")
    
    def on_response_audio_started(self, event: ResponseAudioStartedEvent) -> None:
        logger.info(f"🔊 Response audio started (size: {event.audio_data_size} bytes)")
        self._change_state(ClientState.SPEAKING, "response_playback_started")
    
    def on_response_audio_completed(self, event: ResponseAudioCompletedEvent) -> None:
        logger.info(f"🔊 Response audio completed (time: {event.playback_time_ms:.0f}ms)")
        self._change_state(ClientState.IDLE, "response_playback_completed")
        
        # Reset interruption flag when conversation completes normally
        with self.lock:
            self.interruption_requested = False
            logger.debug("Reset interruption flag after normal completion")
    
    def on_interruption(self, event: InterruptionEvent) -> None:
        logger.info(f"🛑 Interruption detected (was_speaking: {event.was_speaking}, was_processing: {event.was_processing})")
        self._change_state(ClientState.LISTENING, "user_interruption")
    
    def on_error(self, event: ErrorEvent) -> None:
        logger.error(f"❌ Error: {event.error_type} - {event.error_message}")
        self._change_state(ClientState.IDLE, f"error_{event.error_type}")
    
    def on_state_changed(self, event: StateChangedEvent) -> None:
        logger.info(f"🔄 State changed: {event.old_state.value} → {event.new_state.value} ({event.reason})")
