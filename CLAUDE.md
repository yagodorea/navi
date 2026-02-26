# Navi - Codebase Guide

## Overview

Navi is a live transcription application for interviews. It captures audio from an aggregate device (microphone + system audio), transcribes speech in real-time, and optionally provides LLM-powered analysis.

This is a monorepo with two main packages:
- **backend/**: Python/FastAPI service for transcription and analysis
- **frontend/**: Electron app for audio capture and overlay display

## Repository Structure

```
navi/
├── backend/                    # Python/FastAPI backend
│   ├── src/navi/  # Main application code
│   ├── tests/                  # Python tests
│   ├── config/                 # Configuration files
│   ├── context/                # Example interview context files
│   ├── output/                 # Runtime output (transcripts, logs)
│   ├── pyproject.toml
│   ├── pytest.ini
│   ├── requirements.txt
│   ├── requirements-service.txt
│   └── Dockerfile
├── frontend/                   # Electron frontend
│   ├── main.js                 # Electron main process
│   ├── preload.js              # Preload script
│   ├── renderer.js             # Overlay renderer
│   ├── setup.js                # Setup window
│   ├── package.json
│   └── *.html, *.css           # UI files
├── docker-compose.yml          # Docker orchestration
├── .env / .env.example         # Environment configuration
└── README.md
```

---

## Backend (Python/FastAPI)

### Project Structure

```
backend/src/navi/
├── main.py                     # Application orchestrator, entry point
├── config.py                   # Configuration loading (Pydantic models)
├── audio/
│   ├── audio_input.py          # Sounddevice-based audio capture
│   └── audio_manager.py        # Audio capture wrapper
├── transcription/
│   ├── engine_factory.py       # Factory for transcription engines
│   ├── deepgram_streaming_engine.py  # Cloud transcription (Deepgram WebSocket)
│   └── on_device_engine.py     # Local transcription (HuggingFace models)
├── analysis/
│   ├── llm_analyzer.py         # LLM analysis orchestration
│   ├── gemini_client.py        # Google Gemini API client
│   └── conversation_context.py # Conversation state tracking
├── outputs/
│   ├── output_manager.py       # Routes transcriptions to outputs
│   ├── console.py              # Console output
│   ├── text_file.py            # Plain text file output
│   ├── structured_log.py       # JSON log output
│   ├── analysis_console.py     # Analysis display
│   ├── analysis_log.py         # Analysis file output
│   └── initial_analysis_display.py  # Pre-interview analysis display
├── service/                    # FastAPI service mode
│   ├── app.py                  # FastAPI app factory
│   ├── routes.py               # REST + WebSocket handlers
│   ├── session.py              # Session + SessionManager
│   ├── repositories/           # Supabase persistence layer
│   │   ├── base.py             # Database connection
│   │   ├── session.py          # Session repository
│   │   ├── organization.py     # Organization repository
│   │   ├── user.py             # User repository
│   │   ├── api_key.py          # API key repository
│   │   └── position.py         # Position repository
│   ├── models/                 # Pydantic API models
│   └── audio_source.py         # WebSocketAudioSource
├── system_prompts/
│   ├── interview_analysis.py   # LLM prompts for analysis
│   └── granite_transcription.py # On-device model prompts
└── utils/
    ├── logger.py               # Logging setup
    └── audio_utils.py          # Audio utilities
```

### Commands

```bash
cd backend

# Install dependencies
pip install -r requirements.txt

# Run CLI mode (monolith)
python -m navi.main

# Run service mode (FastAPI server)
python -m navi.main --mode service --port 8000

# Run tests
PYTHONPATH=src pytest tests/ -v
```

### Architecture

#### Two-Phase Flow

1. **Pre-Interview Phase**: User selects a context file, LLM analyzes it
2. **Live Recording Phase**: Audio capture + transcription + analysis

#### Data Flow During Recording

```
AudioInput (sounddevice callback)
  → AudioManager callback
  → Main app _handle_audio()
  → TranscriptionEngine.transcribe()
  → [Queued for processing]
  → TranscriptionEngine output_callback
  → Main app _handle_transcription()
  → OutputManager.write_all()
  → [Console, Text File, Structured Log]
  → LLMAnalyzer.process() [if enabled]
```

#### Key Components

| Component | File | Purpose |
|-----------|------|---------|
| `Navi` | `main.py` | Main orchestrator, manages lifecycle |
| `AudioInput` | `audio/audio_input.py` | Captures audio via sounddevice |
| `AudioManager` | `audio/audio_manager.py` | Wraps AudioInput, manages state |
| `DeepgramStreamingEngine` | `transcription/deepgram_streaming_engine.py` | Cloud transcription via WebSocket |
| `OnDeviceEngine` | `transcription/on_device_engine.py` | Local transcription with HuggingFace |
| `LLMAnalyzer` | `analysis/llm_analyzer.py` | Background LLM analysis with threading |
| `OutputManager` | `outputs/output_manager.py` | Routes to console, files, logs |

#### Threading Model

- **Audio Capture**: Sounddevice runs its own callback thread
- **Deepgram**: `send_thread` (sends audio), `listen_thread` (receives results)
- **On-Device**: `process_thread` (runs inference)
- **LLM Analyzer**: `ThreadPoolExecutor` for background analysis

### Service Mode API

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Health check |
| `/sessions` | GET | List all sessions (requires Supabase) |
| `/sessions` | POST | Create session (multipart/form-data with optional context file) |
| `/sessions/{id}` | GET | Get full session data (requires Supabase) |
| `/sessions/{id}` | DELETE | End session, return summary |
| `/sessions/{id}/audio` | WS | Stream audio (PCM int16), receive transcriptions and analyses |
| `/sessions/{id}/transcriptions` | GET | Get transcription logs (requires Supabase) |
| `/sessions/{id}/analyses` | GET | Get analysis logs (requires Supabase) |

### Configuration

Configuration is loaded from `backend/config/default_config.yaml` with Pydantic models in `config.py`.

Key config sections:
- `app`: Log level, general settings
- `audio.device`: Chunk size, device settings
- `transcription`: Engine type (deepgram/on_device), sample rate, model settings
- `analysis`: LLM analysis settings, thresholds, prompts
- `service`: Host, port, max sessions, session timeout, Supabase settings (service mode only)

### Output Files

- `backend/output/transcripts/`: Plain text transcripts
- `backend/output/logs/`: Structured JSON logs
- `backend/output/summaries/`: Final interview summaries

---

## Frontend (Electron)

### Commands

```bash
cd frontend

# Install dependencies
npm install

# Run the Electron app
npm start
```

### Architecture

Audio overlay application for macOS with two-window flow:

#### Startup Flow
1. **Setup Window** (`setup.html`, `setup.js`, `setup.css`) - Device selection dialog
   - Lists available audio input devices
   - Configures WebSocket URL for audio streaming
   - Config persisted to `~/Library/Application Support/experiment-electron/config.json`

2. **Overlay Window** (`overlay.html`, `renderer.js`, `styles.css`) - Transparent corner overlay
   - Always-on-top, click-through, bottom-right corner
   - Displays text received via WebSocket server (port 8765)
   - Streams audio as raw PCM (16kHz, mono, Int16) to configured WebSocket

#### Main Process (`main.js`)
- Manages both setup and overlay windows
- Runs WebSocket server on port 8765 for receiving overlay text
- Handles config persistence via IPC

#### Preload Script (`preload.js`)
Exposes via `window.electron`:
- `getConfig()` / `startStreaming()` - Setup page
- `onOverlayText()` / `onStartAudioCapture()` - Overlay page

### Audio Format

Streams to WebSocket as binary Int16Array (little-endian):
- Sample rate: 16000 Hz
- Channels: 1 (mono)
- Chunk size: 4096 samples (~256ms)

---

## Docker

### Build and run with Docker Compose

```bash
# Build and start services
docker-compose up --build

# Run in background
docker-compose up -d

# View logs
docker-compose logs -f app

# Stop services
docker-compose down
```

The backend service will be available at `http://localhost:8000`.

### Environment Variables

Set in `.env` file at project root:
```bash
DEEPGRAM_API_KEY=your_key_here
GEMINI_API_KEY=your_key_here
```
