## Instructions for running Navi

### Monolith Mode (CLI - default)

1. Install git, clone and pull latest version of repository (`git pull origin main`)
2. Install python 3.6
3. Run pip install -r requirements.txt (in a terminal inside the repository folder)
4. Get api keys from deepgram.com and ai.dev
    * When you create a project on ai.dev, it will be available on https://console.cloud.google.com/
5. Create a billing account on https://console.cloud.google.com/billing/ and add a credit card
6. DO NOT SHARE THESE API KEYS ANYWHERE
7. Add them to the .env file (copy .env.example and rename it to .env)
8. Open `Audio Devices` on MacOS and create an Aggregate Device containing both your microphone and output audio device. The application will auto-detect it.
9. Run `python -m navi.main`

### Service Mode (FastAPI server)

Service mode runs as an HTTP/WebSocket server that accepts audio streams and returns transcriptions.

1. Follow steps 1-7 from Monolith Mode above
2. Run in service mode:
   ```bash
   python -m navi.main --mode service --port 8000
   ```
3. API documentation available at http://localhost:8000/docs