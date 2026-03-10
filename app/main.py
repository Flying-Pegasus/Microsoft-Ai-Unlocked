"""
NyayaAI — FastAPI Application Entry Point

An AI-powered legal awareness assistant for Indian citizens,
accessible via WhatsApp text and voice messages.
"""

import logging
import sys

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pathlib import Path

from app.config import settings
from app.routes.webhook import router as webhook_router

# ── Logging setup ─────────────────────────────────────────────────
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    stream=sys.stdout,
)
logger = logging.getLogger("nyayaai")

# ── FastAPI app ───────────────────────────────────────────────────
app = FastAPI(
    title="NyayaAI",
    description=(
        "AI-powered legal awareness assistant for Indian citizens. "
        "Provides legal guidance via WhatsApp text and voice messages."
    ),
    version="1.0.0",
)

# CORS (for any future web UI or testing)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Ensure temp audio directory exists
AUDIO_DIR = Path("temp_audio")
AUDIO_DIR.mkdir(exist_ok=True)

# ── Routes ────────────────────────────────────────────────────────
app.include_router(webhook_router, tags=["WhatsApp Webhook"])

# Mount static files (CSS, JS, images, etc.)
STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


# ── Root endpoint — serves the landing page ──────────────────────
@app.get("/")
async def root():
    return FileResponse(str(STATIC_DIR / "index.html"))


@app.on_event("startup")
async def startup_event():
    logger.info("=" * 60)
    logger.info("  NyayaAI is starting up...")
    logger.info("=" * 60)

    # Validate critical config
    warnings = []
    provider = settings.LLM_PROVIDER.lower()
    if provider == "gemini":
        if not settings.GEMINI_API_KEY or settings.GEMINI_API_KEY == "PASTE_YOUR_GEMINI_KEY_HERE":
            warnings.append("GEMINI_API_KEY is not set — get one free at https://aistudio.google.com/apikey")
        logger.info("LLM Provider: Google Gemini (model: %s)", settings.GEMINI_MODEL)
    elif provider == "azure":
        if not settings.AZURE_OPENAI_API_KEY:
            warnings.append("AZURE_OPENAI_API_KEY is not set")
        if not settings.AZURE_OPENAI_ENDPOINT:
            warnings.append("AZURE_OPENAI_ENDPOINT is not set")
        logger.info("LLM Provider: Azure OpenAI (deployment: %s)", settings.AZURE_OPENAI_DEPLOYMENT)
    elif provider == "openai":
        if not settings.OPENAI_API_KEY:
            warnings.append("OPENAI_API_KEY is not set")
        logger.info("LLM Provider: OpenAI API (model: %s)", settings.OPENAI_MODEL)
    else:
        warnings.append(f"Unknown LLM_PROVIDER: {settings.LLM_PROVIDER}")

    if not settings.TWILIO_ACCOUNT_SID:
        warnings.append("TWILIO_ACCOUNT_SID is not set")
    if not settings.TWILIO_AUTH_TOKEN:
        warnings.append("TWILIO_AUTH_TOKEN is not set")
    if not settings.TWILIO_WHATSAPP_NUMBER:
        warnings.append("TWILIO_WHATSAPP_NUMBER is not set")

    if warnings:
        for w in warnings:
            logger.warning("⚠️  %s", w)
        logger.warning(
            "Some environment variables are missing. "
            "Copy .env.example to .env and fill in your credentials."
        )
    else:
        logger.info("✅ All critical environment variables are set")

    # Optional: Azure Speech
    if not settings.AZURE_SPEECH_KEY or settings.AZURE_SPEECH_KEY == "your-azure-speech-key":
        logger.info(
            "ℹ️  AZURE_SPEECH_KEY not set — voice features will be disabled"
        )
    else:
        logger.info("✅ Azure Speech enabled (region=%s) — voice features active!", settings.AZURE_SPEECH_REGION)

    # Log Azure Web App detection for debugging
    import os
    website_hostname = os.environ.get("WEBSITE_HOSTNAME")
    if website_hostname:
        logger.info("✅ Running on Azure Web App: https://%s", website_hostname)
    else:
        logger.info("ℹ️  Not running on Azure Web App (WEBSITE_HOSTNAME not set)")

    logger.info("NyayaAI is ready! Webhook URL: POST /webhook")
    logger.info("=" * 60)
