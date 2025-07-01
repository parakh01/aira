"""
Server Package
==============

Real-time AI server components for WebSocket handling, audio processing, and content generation.

Components:
- RealtimeWebSocketServer: Main WebSocket server implementation
- WebSocketManager: WebSocket connection management
- AudioUtils: Audio format conversion and processing utilities
- GameGen: Game content generation engine
- StoryGen: Story content generation engine
"""

# Handle imports for different execution contexts
try:
    # Core server components
    from .websocket_server import RealtimeWebSocketServer
    from .web_socket_manager import WebSocketManager

    # Audio utilities
    from .audio_utils import (
        create_wav_file,
        save_audio_to_file,
        pcm_to_wav_bytes,
        get_audio_info,
        split_audio_chunks,
        validate_pcm_audio
    )

    # Content generation engines
    from .gen_engine import GameGen, StoryGen
    
except ImportError:
    # Fallback for when running as script
    import sys
    from pathlib import Path
    sys.path.append(str(Path(__file__).parent))
    
    from websocket_server import RealtimeWebSocketServer
    from web_socket_manager import WebSocketManager
    from audio_utils import (
        create_wav_file,
        save_audio_to_file,
        pcm_to_wav_bytes,
        get_audio_info,
        split_audio_chunks,
        validate_pcm_audio
    )
    from gen_engine import GameGen, StoryGen

# Export all components
__all__ = [
    # Core server
    'RealtimeWebSocketServer',
    'WebSocketManager',
    
    # Audio utilities
    'create_wav_file',
    'save_audio_to_file', 
    'pcm_to_wav_bytes',
    'get_audio_info',
    'split_audio_chunks',
    'validate_pcm_audio',
    
    # Content generation
    'GameGen',
    'StoryGen',
]