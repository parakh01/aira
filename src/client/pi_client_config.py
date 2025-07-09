"""
Raspberry Pi Client Configuration
================================

Configuration for connecting the Raspberry Pi client to the PC server.
Update the SERVER_HOST with your PC's IP address.
"""

# SERVER CONFIGURATION
# Replace this with your PC's actual IP address
# You can find it by running `ipconfig getifaddr en0` on macOS or `hostname -I` on Linux
SERVER_HOST = "192.168.1.2"  # Auto-updated by setup script
SERVER_PORT = 8765

# AUDIO CONFIGURATION
# Set to True to use local server (your PC) instead of OpenAI/Azure
USE_LOCAL_SERVER = True

# CLIENT IDENTITY
PI_DEVICE_NAME = "raspberry_pi_kitchen"  # Change this to match your device
PI_USER_ID = "kitchen_user"
PI_LOCATION = "kitchen"

def get_server_config():
    """
    Returns the server configuration for the Raspberry Pi client.
    """
    return {
        "host": SERVER_HOST,
        "port": SERVER_PORT,
        "use_local_server": USE_LOCAL_SERVER
    }

def get_pi_identity():
    """
    Returns the Raspberry Pi identity configuration.
    """
    return {
        "device_name": PI_DEVICE_NAME,
        "user_id": PI_USER_ID,
        "location": PI_LOCATION,
        "device_type": "raspberry_pi",
        "client_version": "1.0.0"
    }

def print_connection_info():
    """
    Print connection information for debugging.
    """
    print("🔗 Raspberry Pi Client Configuration:")
    print(f"   Server: {SERVER_HOST}:{SERVER_PORT}")
    print(f"   Device: {PI_DEVICE_NAME}")
    print(f"   Location: {PI_LOCATION}")
    print()
    print("📋 To update your PC's IP address:")
    print("   1. On your PC, run: ipconfig getifaddr en0 (macOS) or hostname -I (Linux)")
    print("   2. Update SERVER_HOST in this file")
    print("   3. Ensure your PC firewall allows port 8765")
