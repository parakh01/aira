import socket
import platform
import os
import uuid
from typing import Dict, Any, Optional
from src.options.realtime_ai_options import RealtimeAIOptions

def create_raspberry_pi_identity(
    user_id: str = "default_user",
    location: str = "unknown",
    custom_name: Optional[str] = None
) -> Dict[str, Any]:
    """Create identity configuration for Raspberry Pi clients."""
    
    hostname = socket.gethostname()
    # TODO add the support for versioning
    
    # Generate or use custom device name
    if custom_name:
        device_name = custom_name
    else:
        device_name = f"Raspberry Pi v 0.0.1 - {hostname}"
    
    # Generate unique client ID
    try:
        # Try to get a consistent MAC address for unique ID
        import uuid
        mac = ':'.join(['{:02x}'.format((uuid.getnode() >> elements) & 0xff) 
                       for elements in range(0,2*6,2)][::-1])
        client_id = f"rpi_{mac.replace(':', '')}"
    except:
        # Fallback to hostname-based ID
        client_id = f"rpi_{hostname}_{str(uuid.uuid4())[:8]}"
    
    return {
        "client_id": client_id,
        "device_name": device_name,
        "user_id": user_id,
        "device_type": "raspberry_pi",
        "client_version": "0.0.1",
        "location": location,
        "timezone": os.getenv("TZ", "UTC"),
        "asr_model": "gpt-4o-mini-transcribe",
        "language": "en"
    }

def create_realtime_options_with_identity(
    base_options: Optional[RealtimeAIOptions] = None,
    identity_config: Optional[Dict[str, Any]] = None
) -> RealtimeAIOptions:
    """Create RealtimeAIOptions with client identity information."""
    
    if base_options is None:
        base_options = RealtimeAIOptions()
    
    if identity_config is None:
        identity_config = create_raspberry_pi_identity()
    
    # Update the options with identity fields
    for key, value in identity_config.items():
        if hasattr(base_options, key) and value is not None:
            setattr(base_options, key, value)
    
    return base_options