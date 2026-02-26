# Navi

An AI-powered interview copilot that provides real-time coaching and insights during live interviews. Navi transcribes audio, analyzes conversations using LLMs, and provides actionable feedback to help interviewers conduct better, more effective interviews.

## Repository Structure

This is a monorepo containing:

```
navi/
├── backend/          # Python/FastAPI backend service
├── frontend/         # Electron desktop application
└── docker-compose.yml
```

| Package | Description |
|---------|-------------|
| **backend/** | Python/FastAPI service for real-time transcription (Deepgram) and LLM analysis (Gemini) |
| **frontend/** | Electron app for audio capture and overlay display |

## What It Does

Navi is a two-phase application designed to assist interviewers in real-time:

### Phase 1: Pre-Interview Analysis
- Load context about the company, role, team, and candidate
- Get AI-generated starter questions tailored to the specific interview
- Review key topics and themes to explore

### Phase 2: Live Interview Coaching
- **Real-time transcription** of both interviewer and candidate using Deepgram streaming API
- **AI-powered analysis** that tracks:
  - Topics being discussed
  - Current conversation themes
  - Positive signals (strengths, achievements, alignment)
  - Red flags (inconsistencies, gaps, concerns)
  - Suggested follow-up questions
- **Post-interview summary** with comprehensive insights and assessments

## Features

- **Dual Audio Capture**: Captures both microphone and system audio (for video calls)
- **Streaming Transcription**: Real-time speech-to-text using Deepgram
- **LLM Analysis**: Powered by Google Gemini for intelligent coaching
- **Context-Aware**: Analyzes conversations based on pre-loaded interview context
- **Real-Time Insights**: Get suggestions and observations as the interview progresses
- **Structured Outputs**: Transcripts, analysis logs, and interview summaries saved to files
- **Desktop Overlay**: Electron app with transparent, always-on-top overlay

## Prerequisites

- Python 3.8 or later (for backend)
- Node.js 18+ (for frontend)
- macOS (for system audio capture)
- Deepgram API key ([get one free](https://deepgram.com))
- Google Gemini API key ([get one free](https://ai.google.dev))

## Quick Start

### 1. Clone and Configure

```bash
# Clone the repository
git clone https://github.com/yagodorea/navi.git
cd navi

# Create environment file
cp .env.example .env
# Edit .env and add your API keys
```

### 2. Backend Setup

```bash
cd backend

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run in CLI mode
python -m navi.main

# Or run in service mode (for frontend integration)
python -m navi.main --mode service --port 8000
```

### 3. Frontend Setup

```bash
cd frontend

# Install dependencies
npm install

# Run the Electron app
npm start
```

### 4. Docker Setup (Alternative)

```bash
# Build and run backend with Docker Compose
docker-compose up --build

# Backend API available at http://localhost:8000
```

## Configuration

### Environment Variables

Create a `.env` file at the project root:

```bash
# Required: Deepgram for transcription
DEEPGRAM_API_KEY=your_deepgram_api_key_here

# Required: Gemini for AI analysis
GEMINI_API_KEY=your_gemini_api_key_here

# Optional: Supabase for persistence (service mode)
SUPABASE_URL=http://localhost:54321
SUPABASE_KEY=your-supabase-anon-key
SUPABASE_ENABLED=true
```

### Backend Configuration

Edit `backend/config/default_config.yaml`:

```yaml
# Audio settings (auto-detects aggregate device)
audio:
  device:
    chunk_size: 1024

# Deepgram streaming transcription
transcription:
  deepgram_api_key: null        # Set via DEEPGRAM_API_KEY env var
  deepgram_model: "nova-2"      # nova-2, nova-3
  language: "en"
  sample_rate: 48000

# LLM analysis (enable for interview coaching)
analysis:
  enabled: true
  provider: "gemini"
  gemini_api_key: null          # Set via GEMINI_API_KEY env var
  gemini_model: "gemini-2.5-flash-lite"
```

## Usage Modes

### CLI Mode (Standalone)

Run the backend directly with audio capture from an aggregate device:

```bash
cd backend
python -m navi.main
```

Controls:
- **Space**: Pause/resume recording
- **Ctrl+C**: Stop and exit

### Service Mode + Electron Frontend

1. Start the backend service:
```bash
cd backend
python -m navi.main --mode service --port 8000
```

2. Start the Electron app:
```bash
cd frontend
npm start
```

3. Configure the WebSocket URL in the Electron setup window to connect to the backend.

## Development

### Running Backend Tests

```bash
cd backend
source venv/bin/activate
pip install pytest pytest-asyncio httpx

# Run all tests
PYTHONPATH=src pytest tests/ -v

# Run with coverage
pip install pytest-cov
PYTHONPATH=src pytest tests/ --cov=navi --cov-report=term-missing
```

### Project Structure

```
backend/src/navi/
├── main.py              # Application entry point
├── config.py            # Configuration management
├── audio/               # Audio capture (aggregate device)
├── transcription/       # Deepgram streaming API integration
├── analysis/            # LLM analyzer, conversation context, Gemini client
├── outputs/             # Console, text files, structured logs, analysis display
├── service/             # FastAPI service mode
└── utils/               # Utilities

frontend/
├── main.js              # Electron main process
├── preload.js           # Preload script
├── setup.js/html/css    # Setup window
├── renderer.js          # Overlay renderer
└── overlay.html/styles  # Overlay window
```

## API Costs

### Deepgram
- Free tier: $200 credit (covers ~40 hours of transcription)
- Pay-as-you-go: ~$0.0043/minute (~$0.26/hour)

### Google Gemini
- Free tier: 15 requests/minute, 1M tokens/day
- Gemini 2.5 Flash Lite: $0.1/MInputTokens + $0.4/MOutputTokens

**1-hour interview cost**: approximately less than $0.20 total (transcription + analysis)

## Troubleshooting

### "Deepgram API key not configured"

1. Sign up for Deepgram: https://deepgram.com
2. Copy your API key
3. Add to `.env`: `DEEPGRAM_API_KEY=your_key_here`

### "Gemini API key not configured"

1. Get API key: https://ai.google.dev
2. Add to `.env`: `GEMINI_API_KEY=your_key_here`

### Analysis not appearing

1. Check `analysis.enabled: true` in config
2. Ensure API keys are set
3. Wait for minimum utterances (default: 4 exchanges before first analysis)
4. Check console for error messages

### Electron app can't connect to backend

1. Ensure backend is running in service mode on port 8000
2. Check the WebSocket URL in the Electron setup window
3. Verify no firewall is blocking the connection

### Rate limit errors (Gemini)

1. Increase `min_seconds_between_requests` in config (e.g., 5.0)
2. Reduce analysis frequency: `utterances_between_analysis: 15`
3. Consider upgrading to paid Gemini tier
