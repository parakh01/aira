# Direct AI Client

This directory contains the implementation of a direct AI client that captures microphone input, sends it to an AI service for processing, and plays back the AI's responses. It supports Raspberry Pi and macOS platforms with configurable audio settings and simple interruption support.

## Prerequisites

- Python 3.8+
- [PortAudio](http://www.portaudio.com/) (required by PyAudio)
- Install Python dependencies:
  ```bash
  pip install -r requirements_client.txt
  ```

## Configuration

- `--client-type`: Specify the platform. Options:
  - `pi` or `raspberry_pi`: Use Raspberry Pi audio settings.
  - `mac`: Use macOS audio settings.

## Usage

1. Navigate to this folder:
   ```bash
   cd direct_client
   ```
2. Run the client:
   ```bash
   python direct_client.py --client-type pi
   ```
3. Speak into the microphone. The client will detect speech, send it to the AI service, and play back the response. You can interrupt the AI response by speaking again.

Alternatively, run the quick start example:
```bash
python quick_start.py
```

## Key Files

- `direct_client.py`: Main entry point for the direct AI client.
- `ai_service_client.py`: Communicates with the AI backend.
- `direct_event_handler.py`: Handles speech events and interruptions.
- `direct_events.py`: Defines events for speech start and end.
- `mac_client_config.py` / `pi_client_config.py`: Platform-specific configurations.
- `quick_start.py`: Example script to get started quickly.

## Troubleshooting

- Ensure your microphone and speakers are correctly connected.
- If you encounter audio device errors, verify PortAudio installation and permissions.
- For detailed logs, adjust the log level in `direct_client.py`.
