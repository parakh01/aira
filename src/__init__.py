"""
Aira Real-time AI System
=========================

A complete real-time AI conversation system with client and server components.

Client Package:
- Audio capture and playback
- Real-time event handling  
- WebSocket communication
- Service management

Server Package:
- WebSocket server implementation
- Audio processing utilities
- Content generation engines
- Prompt templates

Common Package:
- Shared event definitions
- Common data structures

Options Package:
- Configuration management
- Audio stream options
"""

# Version info
__version__ = "1.0.0"
__author__ = "Aira Team"

# Import main components for easy access
from .client import *
from .server import *
from .common import *
from .options import *

# Define what gets imported with "from src import *"
__all__ = [
    # Client components
    'AudioPlayer',
    'AudioCapture', 
    'AudioCaptureEventHandler',
    'AudioStreamManager',
    'RealtimeAIClient',
    'RealtimeAIEventHandler',
    'RealtimeAIServiceManager',
    'VoiceActivityDetector',
    'SileroVoiceActivityDetector',
    'AzureKeywordRecognizer',
    
    # Server components
    'RealtimeWebSocketServer',
    'WebSocketManager',
    'create_wav_file',
    'save_audio_to_file',
    'pcm_to_wav_bytes',
    'get_audio_info',
    'split_audio_chunks',
    'validate_pcm_audio',
    'GameGen',
    'StoryGen',
    
    # Common components (events)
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
    
    # Options
    'RealtimeAIOptions',
    'AudioStreamOptions',
]