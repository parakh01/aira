"""
Client Package
==============

Real-time AI client components for audio processing, event handling, and communication.

Components:
- AudioPlayer: Audio playback with buffer management and sample rate detection
- AudioCapture: Audio input capture with VAD integration
- AudioStreamManager: Audio stream processing and management
- RealtimeAIClient: Main client for real-time AI communication
- RealtimeAIEventHandler: Event processing and response handling
- RealtimeAIServiceManager: Service coordination and lifecycle management
- VAD: Voice Activity Detection
- AzureKeywordRecognizer: Keyword recognition using Azure services
"""

# Audio components
from .audio_playback import AudioPlayer
from .audio_capture import AudioCapture, AudioCaptureEventHandler
from .audio_stream_manager import AudioStreamManager

# Main client components
from .realtime_ai_client import RealtimeAIClient
from .realtime_ai_event_handler import RealtimeAIEventHandler
from .realtime_ai_service_manager import RealtimeAIServiceManager

# Additional components
from .vad import VoiceActivityDetector, SileroVoiceActivityDetector
from .azure_keyword_recognizer import AzureKeywordRecognizer

# Export all components
__all__ = [
    # Audio processing
    'AudioPlayer',
    'AudioCapture',
    'AudioCaptureEventHandler', 
    'AudioStreamManager',
    
    # Core client
    'RealtimeAIClient',
    'RealtimeAIEventHandler',
    'RealtimeAIServiceManager',
    
    # Additional features
    'VoiceActivityDetector',
    'SileroVoiceActivityDetector',
    'AzureKeywordRecognizer',
]