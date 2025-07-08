from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any, Union


@dataclass
class RealtimeAIOptions:
    """Configuration options for the Realtime API client."""
    api_key: str
    model: str
    modalities: List[str] = field(default_factory=lambda: ["text", "audio"])
    instructions: str = "You are a helpful assistant."
    voice: str = "alloy"
    input_audio_format: str = "pcm16"
    output_audio_format: str = "pcm16"
    input_audio_transcription_enabled: bool = True
    input_audio_transcription_model: str = "gpt-4o-mini-transcribe"
    turn_detection: dict = field(default_factory=dict)
    tools: List[dict] = field(default_factory=list)
    tool_choice: str = "auto"
    temperature: float = 0.8
    max_output_tokens: Optional[int] = None
    enable_auto_reconnect: bool = False
    # Local server options
    use_local_server: bool = True
    local_server_host: str = "localhost"
    local_server_port: int = 8765

    # ADD CLIENT IDENTITY FIELDS
    client_id: Optional[str] = None
    device_name: Optional[str] = None
    user_id: Optional[str] = None
    device_type: Optional[str] = None
    client_version: Optional[str] = "1.0.0"
    location: Optional[str] = None
    timezone: Optional[str] = None
    asr_model: Optional[str] = "gpt-4o-mini-transcribe"
    language: Optional[str] = "en"

    speed: Optional[float] = None

    # Device capabilities
    device_capabilities: dict = field(default_factory=dict)
    custom_fields: dict = field(default_factory=dict)

    def __post_init__(self):
        self.validate_options()

    def validate_options(self):
        """Validates provided configuration settings based on expected constraints."""
        # if not self.api_key:
        #     raise ValueError("API key must be provided.")
        if not self.model:
            raise ValueError("Model must be specified.")