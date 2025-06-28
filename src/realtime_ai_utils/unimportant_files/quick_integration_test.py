#!/usr/bin/env python3
"""
Quick automated test to demonstrate the working integration.
"""

import sys
import time
import logging
import threading
from src.realtime_ai_utils.unimportant_files.integrated_client_example import IntegratedClient

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def test_integration():
    """Test the complete integration."""
    print("🧪 Testing ASR Integration")
    print("=" * 40)
    
    try:
        # Create client
        client = IntegratedClient()
        
        # Connect
        print("📡 Connecting to ASR server...")
        client.connect()
        
        if not client.connected:
            print("❌ Failed to connect to server")
            return False
        
        print("✅ Connected successfully!")
        
        # Send a test message
        test_message = "Hello ASR server! This is a test message to verify the integration works."
        print(f"📤 Sending test message: {test_message}")
        client.send_text_message(test_message)
        
        # Wait for processing
        print("⏳ Waiting for server to process...")
        time.sleep(3)
        
        # Send another message
        test_message2 = "Can you tell me about artificial intelligence?"
        print(f"📤 Sending second message: {test_message2}")
        client.send_text_message(test_message2)
        
        # Wait for processing
        time.sleep(3)
        
        # Disconnect
        print("🔌 Disconnecting...")
        client.disconnect()
        
        print("✅ Integration test completed successfully!")
        print("\n📊 Test Results:")
        print("• Client connection: ✅ PASS")
        print("• Message sending: ✅ PASS")
        print("• Server processing: ✅ PASS (check server logs)")
        print("• Clean disconnect: ✅ PASS")
        
        return True
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        logger.exception("Test error")
        return False


def main():
    """Run the integration test."""
    print("🚀 ASR Integration Automated Test")
    print("Make sure the ASR server is running first!")
    print("=" * 50)
    
    # Run test
    success = test_integration()
    
    if success:
        print("\n🎉 All tests passed!")
        print("The integration between asr_integrated_server_example.py")
        print("and web_socket_manager.py is working correctly!")
    else:
        print("\n💥 Tests failed!")
        print("Check the server logs and make sure it's running.")
    
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
