"""
Common Package
==============

Shared components and event definitions used by both client and server.

Components:
- RealtimeAIEvents: Event classes for real-time AI communication
- Event definitions following OpenAI Realtime API specification
"""

# Import all event classes
from .realtime_ai_events import (
    # Base event class
    EventBase,
    
    # Error events
    ErrorDetails,
    ErrorEvent,
    
    # Audio events
    InputAudioBufferSpeechStarted,
    InputAudioBufferSpeechStopped,
    InputAudioBufferCommitted,
    InputAudioBufferCleared,
    
    # Response events
    ResponseCreated,
    ResponseDone,
    ResponseContentPartAdded,
    ResponseContentPartDone,
    ResponseOutputItemAdded,
    ResponseOutputItemDone,
    
    # Audio response events
    ResponseAudioDelta,
    ResponseAudioDone,
    ResponseAudioTranscriptDelta,
    ResponseAudioTranscriptDone,
    
    # Conversation events
    ConversationItemCreated,
    ConversationItemInputAudioTranscriptionCompleted,
    
    # Session events
    SessionCreated,
    SessionUpdated,
    
    # Rate limiting events
    RateLimit,
    RateLimitsUpdated,
    
    # Function call events
    ResponseFunctionCallArgumentsDelta,
    ResponseFunctionCallArgumentsDone,
    
    # Connection events
    ReconnectedEvent,
)

# Export all events
__all__ = [
    'EventBase',
    'ErrorDetails',
    'ErrorEvent',
    'InputAudioBufferSpeechStarted',
    'InputAudioBufferSpeechStopped', 
    'InputAudioBufferCommitted',
    'InputAudioBufferCleared',
    'ResponseCreated',
    'ResponseDone',
    'ResponseContentPartAdded',
    'ResponseContentPartDone',
    'ResponseOutputItemAdded',
    'ResponseOutputItemDone',
    'ResponseAudioDelta',
    'ResponseAudioDone',
    'ResponseAudioTranscriptDelta',
    'ResponseAudioTranscriptDone',
    'ConversationItemCreated',
    'ConversationItemInputAudioTranscriptionCompleted',
    'SessionCreated',
    'SessionUpdated',
    'RateLimit',
    'RateLimitsUpdated',
    'ResponseFunctionCallArgumentsDelta',
    'ResponseFunctionCallArgumentsDone',
    'ReconnectedEvent',
]