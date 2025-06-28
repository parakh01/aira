#!/usr/bin/env python3
"""
Demo script showing the complete integration between:
- ASR Integrated Server (asr_integrated_server_example.py)
- WebSocket Manager Client (web_socket_manager.py via service manager)

This script starts both components and demonstrates the full pipeline.
"""

import subprocess
import time
import threading
import signal
import sys
import os
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class IntegratedDemo:
    """
    Demonstrates the complete ASR integration by running both server and client.
    """
    
    def __init__(self):
        self.server_process = None
        self.client_thread = None
        self.demo_running = True
        
    def start_server(self):
        """Start the ASR integrated server."""
        try:
            logger.info("Starting ASR Integrated Server...")
            self.server_process = subprocess.Popen([
                sys.executable, 
                "asr_integrated_server_example.py"
            ], cwd=os.path.dirname(__file__))
            
            # Give server time to start
            time.sleep(3)
            logger.info("Server started successfully")
            return True
            
        except Exception as e:
            logger.error(f"Failed to start server: {e}")
            return False
    
    def start_client_demo(self):
        """Start a demo client that sends some test messages."""
        def client_demo():
            try:
                # Import here to avoid circular imports
                from src.realtime_ai_utils.unimportant_files.integrated_client_example import IntegratedClient
                
                logger.info("Starting demo client...")
                client = IntegratedClient()
                client.connect()
                
                # Send some demo messages
                demo_messages = [
                    "Hello, this is a test message.",
                    "How are you doing today?",
                    "Can you tell me about artificial intelligence?",
                    "What's the weather like?"
                ]
                
                for i, message in enumerate(demo_messages):
                    if not self.demo_running:
                        break
                        
                    logger.info(f"Sending demo message {i+1}: {message}")
                    client.send_text_message(message)
                    
                    # Wait for response
                    time.sleep(5)
                
                client.disconnect()
                logger.info("Demo client finished")
                
            except Exception as e:
                logger.error(f"Client demo error: {e}")
        
        self.client_thread = threading.Thread(target=client_demo, daemon=True)
        self.client_thread.start()
    
    def stop(self):
        """Stop both server and client."""
        self.demo_running = False
        
        if self.server_process:
            logger.info("Stopping server...")
            self.server_process.terminate()
            try:
                self.server_process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.server_process.kill()
            
        if self.client_thread:
            logger.info("Waiting for client to finish...")
            self.client_thread.join(timeout=5)
    
    def run_interactive_demo(self):
        """Run an interactive demo where user can send messages."""
        try:
            from src.realtime_ai_utils.unimportant_files.integrated_client_example import IntegratedClient
            
            logger.info("Starting interactive demo...")
            client = IntegratedClient()
            client.connect()
            
            print("\n" + "=" * 50)
            print("🎤 INTERACTIVE ASR INTEGRATION DEMO")
            print("=" * 50)
            print("The server is processing with the following pipeline:")
            print("1. Audio Input → ASR (Speech-to-Text)")
            print("2. Text → LLM (Language Model)")
            print("3. Response Text → TTS (Text-to-Speech)")
            print("4. Audio Response sent back to client")
            print()
            print("Available commands:")
            print("  text <message>  - Send a text message")
            print("  quit           - Exit the demo")
            print("=" * 50)
            
            while self.demo_running:
                try:
                    command = input("\n> ").strip()
                    
                    if command.lower() == "quit":
                        break
                    elif command.startswith("text "):
                        message = command[5:]
                        if message:
                            print(f"📤 Sending: {message}")
                            client.send_text_message(message)
                            print("⏳ Processing with ASR → LLM → TTS pipeline...")
                        else:
                            print("❌ Please provide a message after 'text'")
                    else:
                        print("❌ Unknown command. Use 'text <message>' or 'quit'")
                        
                except EOFError:
                    break
                except KeyboardInterrupt:
                    break
            
            client.disconnect()
            
        except Exception as e:
            logger.error(f"Interactive demo error: {e}")


def signal_handler(signum, frame):
    """Handle Ctrl+C gracefully."""
    print("\n🛑 Stopping demo...")
    demo.stop()
    sys.exit(0)


def main():
    """Run the complete integration demo."""
    global demo
    
    print("🚀 ASR Integration Demo")
    print("=" * 40)
    print("This demo shows the complete integration:")
    print("• Server: asr_integrated_server_example.py")
    print("• Client: web_socket_manager.py (via service manager)")
    print("• Pipeline: Audio → ASR → LLM → TTS → Audio")
    print()
    
    # Setup signal handler
    signal.signal(signal.SIGINT, signal_handler)
    
    demo = IntegratedDemo()
    
    try:
        # Start the server
        if not demo.start_server():
            print("❌ Failed to start server")
            return
        
        print("✅ Server started successfully!")
        print("💡 The server saves debug audio files as: debug_audio_<item_id>.wav")
        print()
        
        # Ask user what type of demo to run
        print("Choose demo mode:")
        print("1. Interactive mode (you send messages)")
        print("2. Automated demo (sends test messages)")
        print("3. Server only (just run the server)")
        
        choice = input("Enter choice (1-3): ").strip()
        
        if choice == "1":
            demo.run_interactive_demo()
        elif choice == "2":
            demo.start_client_demo()
            print("🤖 Running automated demo...")
            print("The client will send several test messages.")
            print("Check the terminal output to see the ASR processing!")
            
            # Keep running until interrupted
            while demo.demo_running:
                time.sleep(1)
        elif choice == "3":
            print("🖥️  Server is running...")
            print("You can now run the client separately:")
            print("   python integrated_client_example.py")
            print("Press Ctrl+C to stop the server.")
            
            # Keep server running
            while demo.demo_running:
                time.sleep(1)
        else:
            print("❌ Invalid choice")
            
    except Exception as e:
        print(f"❌ Demo error: {e}")
        logger.exception("Demo error")
    finally:
        demo.stop()
        print("✅ Demo stopped")


if __name__ == "__main__":
    main()
