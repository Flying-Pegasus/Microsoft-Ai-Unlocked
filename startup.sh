#!/bin/bash
# Azure App Service startup script for NyayaAI
# NOTE: Do NOT use set -e — dependency installation may fail on some
# containers, and we want the app to start regardless.

echo "===== NyayaAI Startup Script ====="
echo "Date: $(date)"
echo "Python: $(python --version 2>&1 || echo 'Not found')"
echo "Working dir: $(pwd)"
echo "Files: $(ls -la 2>&1 | head -5)"

# Install system dependencies for Azure Speech SDK and audio processing
# Azure App Service Linux containers allow apt-get with proper error handling
install_dependencies() {
    echo "Checking system dependencies..."
    
    PACKAGES_TO_INSTALL=""
    
    # Check for ffmpeg (needed for pydub audio conversion)
    if ! command -v ffmpeg &>/dev/null; then
        PACKAGES_TO_INSTALL="$PACKAGES_TO_INSTALL ffmpeg"
    else
        echo "ffmpeg: OK"
    fi
    
    # Check for libraries needed by Azure Speech SDK
    if ! ldconfig -p 2>/dev/null | grep -q libssl; then
        PACKAGES_TO_INSTALL="$PACKAGES_TO_INSTALL libssl-dev"
    else
        echo "libssl: OK"
    fi
    
    if ! ldconfig -p 2>/dev/null | grep -q libasound; then
        PACKAGES_TO_INSTALL="$PACKAGES_TO_INSTALL libasound2"
    else
        echo "libasound: OK"
    fi
    
    # Install missing packages
    if [ -n "$PACKAGES_TO_INSTALL" ]; then
        echo "Installing: $PACKAGES_TO_INSTALL"
        apt-get update -qq 2>/dev/null || true
        apt-get install -y -qq $PACKAGES_TO_INSTALL 2>/dev/null || {
            echo "Warning: Could not install some packages. Voice features may not work."
            echo "This is normal if the container doesn't allow apt-get."
        }
    else
        echo "All system dependencies satisfied."
    fi
}

# Try to install dependencies (may fail on some containers, that's OK)
install_dependencies || echo "Dependency installation skipped."

# Create required directories
echo "Creating audio directories..."
mkdir -p temp_audio tts_audio

# Log environment info
echo "Environment check:"
echo "  WEBSITE_HOSTNAME: ${WEBSITE_HOSTNAME:-'Not set (not on Azure)'}"
echo "  AZURE_SPEECH_REGION: ${AZURE_SPEECH_REGION:-'Not set'}"
echo "  LLM_PROVIDER: ${LLM_PROVIDER:-'Not set'}"

# Start the FastAPI app with gunicorn + uvicorn workers
echo "Starting NyayaAI server..."
exec gunicorn app.main:app \
    --workers 1 \
    --worker-class uvicorn.workers.UvicornWorker \
    --bind 0.0.0.0:8000 \
    --timeout 120 \
    --access-logfile - \
    --error-logfile -
