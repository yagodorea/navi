# Audio Overlay for macOS

A transparent, always-on-top overlay that streams microphone audio via WebSocket and displays text received from a WebSocket server.

## How It Works

1. **Setup Window** - Select your audio input device and configure the WebSocket URL
2. **Overlay Window** - A click-through overlay in the bottom-right corner that:
   - Streams audio as raw PCM (16kHz, mono, Int16) to your configured WebSocket
   - Displays text received from the built-in WebSocket server (port 8765)

## Running

```bash
# Install dependencies
npm install

# Start the app
npm start
```

## Capturing System Audio (Aggregate Device)

To capture both your microphone and audio from interview software (Zoom, Meet, etc.), create an Aggregate Device:

1. Open **Audio MIDI Setup** (search in Spotlight)
2. Click the **+** button in the bottom-left corner
3. Select **Create Aggregate Device**
4. Check the boxes for:
   - Your microphone
   - Your system output (e.g., "MacBook Pro Speakers" or external audio interface)
5. Rename it to something like "Interview Capture"
6. In the app's setup window, select this aggregate device as your audio input

## Audio Format

- Sample rate: 16000 Hz
- Channels: 1 (mono)
- Format: Int16 (little-endian)
- Chunk size: 4096 samples (~256ms)
