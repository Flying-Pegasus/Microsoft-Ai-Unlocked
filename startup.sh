#!/bin/bash
# Azure App Service startup script for NyayaAI

# Install system dependency for audio processing
apt-get update && apt-get install -y ffmpeg 2>/dev/null || true

# Create required directories
mkdir -p temp_audio tts_audio

# Start the FastAPI app with uvicorn
gunicorn app.main:app \
    --workers 2 \
    --worker-class uvicorn.workers.UvicornWorker \
    --bind 0.0.0.0:8000 \
    --timeout 120 \
    --access-logfile - \
    --error-logfile -
