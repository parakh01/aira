#!/usr/bin/env python3
"""
Test to verify that transcript event warnings are fixed.
"""

import asyncio
import logging
import sys
import os

# Add the current directory to the path for imports
sys.path.append(os.path.dirname(__file__))

from integrated_client_example import IntegratedClient

# Set up logging to catch warnings
logging.basicConfig(level=logging.DEBUG, format='%(levelname)s:%(name)s:%(message)s')
logger = logging.getLogger(__name__)


async def test_transcript_events():
    """Test that transcript events are handled without warnings."""
    print("🧪 Testing Transcript Event Handling")
    print("=" * 50)
    
    client = IntegratedClient()
    
    try:
        # Connect to server
        print("📡 Connecting to server...")
        client.connect()
        
        # Send multiple test messages to trigger transcript events
        test_messages = [
            "Hello, this is the first test message for transcript events.",
            "This is a second message to verify consistent handling.",
            "Final test message with some special characters: @#$% and numbers 123."
        ]
        
        for i, message in enumerate(test_messages, 1):
            print(f"\n📤 Sending test message {i}: '{message}'")
            client.send_text_message(message)
            
            # Wait for processing and response
            print("⏳ Waiting for server processing...")
            await asyncio.sleep(4)
        
        print("\n✅ All test messages sent successfully!")
        print("📋 Check the logs above for any warnings about unknown message types.")
        print("If you see 'response.audio.transcript.delta' or 'response.audio.transcript.done' warnings,")
        print("the fix needs adjustment. If not, the fix is working!")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        logger.exception("Test error")
    finally:
        # Disconnect
        print("\n🔌 Disconnecting...")
        client.disconnect()
        print("✅ Test completed!")


def main():
    """Run the transcript event test."""
    print("🚀 Transcript Event Warning Fix Test")
    print("Make sure the production server is running!")
    print("=" * 60)
    
    # Run the test
    asyncio.run(test_transcript_events())


if __name__ == "__main__":
    main()
