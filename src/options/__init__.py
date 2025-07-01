"""
Options Package
===============

Configuration management for real-time AI client and server components.

Components:
- RealtimeAIOptions: Main configuration for real-time AI connections
- AudioStreamOptions: Audio stream configuration and parameters
"""

# Import configuration classes
from .realtime_ai_options import RealtimeAIOptions
from .audio_stream_options import AudioStreamOptions

# Export all options
__all__ = [
    'RealtimeAIOptions',
    'AudioStreamOptions',
]