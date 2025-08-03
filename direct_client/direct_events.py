#!/usr/bin/env python3
"""
Direct Client Events
===================

Event system for the direct AI client to handle real-time interactions,
interruptions, and state management.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, Optional
from enum import Enum
import uuid

class ClientState(Enum):
    """Client state management for audio processing."""
    IDLE = "idle"
    LISTENING = "listening" 
    PROCESSING = "processing"
    SPEAKING = "speaking"

@dataclass
class EventBase:
    """Base class for all direct client events."""
    event_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: float = field(default_factory=lambda: __import__('time').time())

@dataclass
class SpeechStartedEvent(EventBase):
    """Event fired when user speech is detected."""
    audio_start_time: float = field(default_factory=lambda: __import__('time').time())

@dataclass
class SpeechEndedEvent(EventBase):
    """Event fired when user speech ends."""
    audio_end_time: float = field(default_factory=lambda: __import__('time').time())
    audio_data: bytes = b""
    duration_ms: float = 0.0

@dataclass
class ProcessingStartedEvent(EventBase):
    """Event fired when AI processing begins."""
    audio_data_size: int = 0

@dataclass
class ProcessingCompletedEvent(EventBase):
    """Event fired when AI processing completes."""
    transcribed_text: str = ""
    response_text: str = ""
    processing_time_ms: float = 0.0

@dataclass
class ResponseAudioStartedEvent(EventBase):
    """Event fired when response audio playback begins."""
    audio_data_size: int = 0

@dataclass
class ResponseAudioCompletedEvent(EventBase):
    """Event fired when response audio playback completes."""
    playback_time_ms: float = 0.0

@dataclass
class InterruptionEvent(EventBase):
    """Event fired when user interrupts during response playback."""
    interruption_time: float = field(default_factory=lambda: __import__('time').time())
    was_speaking: bool = False
    was_processing: bool = False

@dataclass
class ErrorEvent(EventBase):
    """Event fired when an error occurs."""
    error_type: str = ""
    error_message: str = ""
    context: Dict[str, Any] = field(default_factory=dict)

@dataclass
class StateChangedEvent(EventBase):
    """Event fired when client state changes."""
    old_state: ClientState = ClientState.IDLE
    new_state: ClientState = ClientState.IDLE
    reason: str = ""
