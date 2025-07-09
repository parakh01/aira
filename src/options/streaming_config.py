"""
Streaming Configuration for Real-time Audio Processing
======================================================

Unified configuration parameters for the streaming audio processing system.
This replaces the previous dual configuration files with a single, comprehensive system.
"""

# ========================================================================
# CORE STREAMING PARAMETERS
# ========================================================================

# Audio chunk settings - optimized for lowest latency
STREAMING_CHUNK_DURATION_MS = 25     # Reduced from 50ms to 25ms for even lower latency
STREAMING_PROCESSING_INTERVAL = 0.2  # Reduced from 0.3 to 0.2 for faster processing
STREAMING_BUFFER_SIZE = 800          # Reduced from 1200 to minimize buffering delay

# ========================================================================
# RESPONSE BEHAVIOR
# ========================================================================

# Response settings
ENABLE_PARTIAL_RESPONSES = False     # Whether to generate AI responses while user is speaking
ENABLE_PARTIAL_TRANSCRIPTION = True # Whether to send transcription updates while speaking  
ENABLE_INTERRUPTION = True          # Whether AI can be interrupted by user speech

# ========================================================================
# NETWORK & PERFORMANCE OPTIMIZATION
# ========================================================================

# Network settings - optimized for faster responses
AUDIO_CHUNK_SIZE_BYTES = 2048        # Reduced from 4096 to 2048 for lower latency per chunk
RESPONSE_DELAY_MS = 0.5              # Reduced from 1ms to 0.5ms for minimal delay
WEBSOCKET_PING_INTERVAL = 15         # Increased from 10 to reduce overhead
WEBSOCKET_PING_TIMEOUT = 3           # Reduced from 5 for faster timeout detection

# ========================================================================
# PROCESSING THRESHOLDS
# ========================================================================

# Audio processing limits - optimized for responsiveness
MIN_AUDIO_DURATION_FOR_PROCESSING = 0.3  # Reduced from 0.5 to process audio sooner
MAX_AUDIO_BUFFER_DURATION = 8.0          # Reduced from 10.0 for faster processing

# VAD settings for streaming - optimized for faster detection
STREAMING_MIN_SILENCE_DURATION = 1.0     # Reduced from 1.5 for quicker silence detection
STREAMING_BUFFER_DURATION_SEC = 2.0      # Reduced from 2.5 for less buffering

# ========================================================================
# QUALITY VS LATENCY TRADE-OFFS
# ========================================================================

PRIORITIZE_LATENCY = True            # True for low latency, False for quality
ASR_STREAMING_MODE = True            # Enable streaming ASR if available
TTS_STREAMING_MODE = False           # Disable streaming TTS for complete audio delivery

# TTS-specific settings - optimized for non-streaming
TTS_SENTENCE_STREAMING = False       # Disable sentence streaming for complete audio
TTS_CHUNK_SIZE_MS = 150             # Reduced from 200ms for faster streaming
TTS_ENGINE_PREFERENCE = "openai"     # OpenAI TTS is generally faster than "auto"
TTS_QUALITY_LEVEL = "standard"      # Use standard quality for non-streaming (changed from "draft")

# ========================================================================
# DEBUG AND MONITORING
# ========================================================================

ENABLE_STREAMING_DEBUG = True        # Enable detailed streaming logs
SAVE_STREAMING_AUDIO = False         # Save streaming audio chunks for debugging
MONITOR_LATENCY = True               # Track and log latency metrics

# ========================================================================
# CONFIGURATION CLASS
# ========================================================================

class StreamingConfig:
    """Configuration class for streaming parameters with preset optimization modes."""
    
    def __init__(self):
        # Load all constants into instance variables
        self.chunk_duration_ms = STREAMING_CHUNK_DURATION_MS
        self.processing_interval = STREAMING_PROCESSING_INTERVAL
        self.buffer_size = STREAMING_BUFFER_SIZE
        self.enable_partial_responses = ENABLE_PARTIAL_RESPONSES
        self.enable_partial_transcription = ENABLE_PARTIAL_TRANSCRIPTION
        self.enable_interruption = ENABLE_INTERRUPTION
        self.audio_chunk_size = AUDIO_CHUNK_SIZE_BYTES
        self.response_delay_ms = RESPONSE_DELAY_MS
        self.websocket_ping_interval = WEBSOCKET_PING_INTERVAL
        self.websocket_ping_timeout = WEBSOCKET_PING_TIMEOUT
        self.min_audio_duration = MIN_AUDIO_DURATION_FOR_PROCESSING
        self.max_buffer_duration = MAX_AUDIO_BUFFER_DURATION
        self.min_silence_duration = STREAMING_MIN_SILENCE_DURATION
        self.buffer_duration_sec = STREAMING_BUFFER_DURATION_SEC
        self.prioritize_latency = PRIORITIZE_LATENCY
        self.asr_streaming = ASR_STREAMING_MODE
        self.tts_streaming = TTS_STREAMING_MODE
        self.tts_sentence_streaming = TTS_SENTENCE_STREAMING
        self.tts_chunk_size_ms = TTS_CHUNK_SIZE_MS
        self.tts_engine_preference = TTS_ENGINE_PREFERENCE
        self.tts_quality_level = TTS_QUALITY_LEVEL
        self.debug_enabled = ENABLE_STREAMING_DEBUG
        self.save_audio = SAVE_STREAMING_AUDIO
        self.monitor_latency = MONITOR_LATENCY
    
    def apply_optimization_mode(self, mode: str = "balanced"):
        """Apply optimized configuration for different use cases."""
        if mode == "low_latency":
            self.chunk_duration_ms = 20          # Ultra-small chunks for minimal latency
            self.processing_interval = 0.15      # Even faster processing
            self.enable_partial_responses = False
            self.prioritize_latency = True
            self.response_delay_ms = 0.25        # Absolute minimal delay
            self.audio_chunk_size = 256          # Very small response chunks
            self.min_silence_duration = 0.8     # Super quick silence detection
            # TTS optimizations for ultra-low latency
            self.tts_streaming = True
            self.tts_sentence_streaming = True
            self.tts_chunk_size_ms = 75          # Very small TTS chunks
            self.tts_quality_level = "draft"     # Fastest quality
            self.tts_engine_preference = "openai"  # Consistently fast engine
        elif mode == "high_quality":
            self.chunk_duration_ms = 100         # Larger chunks for quality
            self.processing_interval = 0.5       # Less frequent processing  
            self.enable_partial_responses = True
            self.prioritize_latency = False
            self.response_delay_ms = 20          # Allow time for quality
            self.audio_chunk_size = 2048         # Larger response chunks
            self.min_silence_duration = 2.5     # More patience for silence
            # TTS optimizations for high quality
            self.tts_streaming = False           # Use complete TTS for quality
            self.tts_sentence_streaming = False
            self.tts_chunk_size_ms = 500         # Larger TTS chunks
            self.tts_quality_level = "high"      # Higher quality
        elif mode == "balanced":
            # Use default values (already set in __init__)
            pass
        
        return self

    def get_audio_capture_params(self):
        """Get parameters specifically for AudioCapture initialization."""
        return {
            'streaming_mode': True,
            'chunk_duration_ms': self.chunk_duration_ms,
            'buffer_duration_sec': self.buffer_duration_sec,
            'vad_parameters': {
                'min_silence_duration': self.min_silence_duration
            }
        }
    
    def get_streaming_processor_params(self):
        """Get parameters for StreamingAudioProcessor initialization."""
        return {
            'processing_interval': self.processing_interval,
            'enable_partial_responses': self.enable_partial_responses,
            'monitor_latency': self.monitor_latency
        }
    
    def get_server_params(self):
        """Get parameters for server configuration."""
        return {
            'audio_chunk_size': self.audio_chunk_size,
            'response_delay_ms': self.response_delay_ms,
            'websocket_ping_interval': self.websocket_ping_interval,
            'websocket_ping_timeout': self.websocket_ping_timeout
        }

# Default configuration instance - can be imported and used throughout the system
streaming_config = StreamingConfig()

# ========================================================================
# CONVENIENCE FUNCTIONS
# ========================================================================

def get_config(mode: str = "balanced") -> StreamingConfig:
    """Get a configured StreamingConfig instance for the specified optimization mode."""
    config = StreamingConfig()
    return config.apply_optimization_mode(mode)

def get_low_latency_config() -> StreamingConfig:
    """Get configuration optimized for lowest possible latency."""
    return get_config("low_latency")

def get_high_quality_config() -> StreamingConfig:
    """Get configuration optimized for highest quality.""" 
    return get_config("high_quality")

def get_balanced_config() -> StreamingConfig:
    """Get balanced configuration (default)."""
    return get_config("balanced")
