# Import all classes and functions from realtime_ai_utils package

# Audio Stream related imports
from .audio_stream_manager import AudioStreamManager
from .audio_stream_options import AudioStreamOptions

# Realtime AI Client
from .realtime_ai_client import RealtimeAIClient

# Event Handler
from .realtime_ai_event_handler import RealtimeAIEventHandler

# Events - Import all event classes
from .realtime_ai_events import (
    EventBase,
    ErrorDetails,
    ErrorEvent,
    InputAudioBufferSpeechStopped,
    InputAudioBufferCommitted,
    ConversationItemCreated,
    ResponseCreated,
    ResponseContentPartAdded,
    ResponseAudioDelta,
    ResponseAudioTranscriptDelta,
    RateLimit,
    RateLimitsUpdated,
    ConversationItemInputAudioTranscriptionCompleted,
    ResponseAudioDone,
    ResponseAudioTranscriptDone,
    ResponseContentPartDone,
    ResponseOutputItemDone,
    ResponseDone,
    SessionCreated,
    SessionUpdated,
    InputAudioBufferSpeechStarted,
    ResponseOutputItemAdded,
    ResponseFunctionCallArgumentsDelta,
    ResponseFunctionCallArgumentsDone,
    InputAudioBufferCleared,
    ReconnectedEvent
)

# Configuration Options
from .realtime_ai_options import RealtimeAIOptions

# Service Manager
from .realtime_ai_service_manager import RealtimeAIServiceManager

# WebSocket components
from .web_socket_manager import WebSocketManager
from .websocket_server import RealtimeWebSocketServer

# Audio utilities
from .audio_utils import (
    create_wav_file,
    save_audio_to_file,
    pcm_to_wav_bytes,
    get_audio_info,
    split_audio_chunks,
    validate_pcm_audio,
    example_save_debug_audio,
    example_prepare_for_whisper
)

# Define what gets imported when using "from realtime_ai_utils import *"
__all__ = [
    # Audio Stream
    'AudioStreamManager',
    'AudioStreamOptions',
    
    # Main Client
    'RealtimeAIClient',
    
    # Event Handler
    'RealtimeAIEventHandler',
    
    # Event Classes
    'EventBase',
    'ErrorDetails',
    'ErrorEvent',
    'InputAudioBufferSpeechStopped',
    'InputAudioBufferCommitted',
    'ConversationItemCreated',
    'ResponseCreated',
    'ResponseContentPartAdded',
    'ResponseAudioDelta',
    'ResponseAudioTranscriptDelta',
    'RateLimit',
    'RateLimitsUpdated',
    'ConversationItemInputAudioTranscriptionCompleted',
    'ResponseAudioDone',
    'ResponseAudioTranscriptDone',
    'ResponseContentPartDone',
    'ResponseOutputItemDone',
    'ResponseDone',
    'SessionCreated',
    'SessionUpdated',
    'InputAudioBufferSpeechStarted',
    'ResponseOutputItemAdded',
    'ResponseFunctionCallArgumentsDelta',
    'ResponseFunctionCallArgumentsDone',
    'InputAudioBufferCleared',
    'ReconnectedEvent',
    
    # Configuration
    'RealtimeAIOptions',
    
    # Service Manager
    'RealtimeAIServiceManager',
    
    # WebSocket components
    'WebSocketManager',
    'RealtimeWebSocketServer',
    
    # Audio utilities
    'create_wav_file',
    'save_audio_to_file',
    'pcm_to_wav_bytes',
    'get_audio_info',
    'split_audio_chunks',
    'validate_pcm_audio',
    'example_save_debug_audio',
    'example_prepare_for_whisper'
]