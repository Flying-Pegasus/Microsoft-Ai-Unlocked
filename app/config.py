"""
NyayaAI Configuration — loads settings from environment variables.
"""

import os
from dataclasses import dataclass, field
from dotenv import load_dotenv

load_dotenv()


@dataclass
class Settings:
    """Application settings loaded from environment variables."""

    # ── LLM Provider ──────────────────────────────────────────────
    LLM_PROVIDER: str = field(
        default_factory=lambda: os.getenv("LLM_PROVIDER", "gemini")  # "gemini", "azure", or "openai"
    )

    # ── Google Gemini (FREE — recommended) ────────────────────────
    GEMINI_API_KEY: str = field(
        default_factory=lambda: os.getenv("GEMINI_API_KEY", "")
    )
    GEMINI_MODEL: str = field(
        default_factory=lambda: os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
    )

    # ── Azure OpenAI ──────────────────────────────────────────────
    AZURE_OPENAI_ENDPOINT: str = field(
        default_factory=lambda: os.getenv("AZURE_OPENAI_ENDPOINT", "")
    )
    AZURE_OPENAI_API_KEY: str = field(
        default_factory=lambda: os.getenv("AZURE_OPENAI_API_KEY", "")
    )
    AZURE_OPENAI_DEPLOYMENT: str = field(
        default_factory=lambda: os.getenv("AZURE_OPENAI_DEPLOYMENT", "gpt-4o")
    )
    AZURE_OPENAI_API_VERSION: str = field(
        default_factory=lambda: os.getenv("AZURE_OPENAI_API_VERSION", "2024-12-01-preview")
    )

    # ── Direct OpenAI API (fallback) ─────────────────────────────
    OPENAI_API_KEY: str = field(
        default_factory=lambda: os.getenv("OPENAI_API_KEY", "")
    )
    OPENAI_MODEL: str = field(
        default_factory=lambda: os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    )

    # ── Azure Speech ──────────────────────────────────────────────
    AZURE_SPEECH_KEY: str = field(
        default_factory=lambda: os.getenv("AZURE_SPEECH_KEY", "")
    )
    AZURE_SPEECH_REGION: str = field(
        default_factory=lambda: os.getenv("AZURE_SPEECH_REGION", "centralindia")
    )

    # ── Twilio ────────────────────────────────────────────────────
    TWILIO_ACCOUNT_SID: str = field(
        default_factory=lambda: os.getenv("TWILIO_ACCOUNT_SID", "")
    )
    TWILIO_AUTH_TOKEN: str = field(
        default_factory=lambda: os.getenv("TWILIO_AUTH_TOKEN", "")
    )
    TWILIO_WHATSAPP_NUMBER: str = field(
        default_factory=lambda: os.getenv("TWILIO_WHATSAPP_NUMBER", "")
    )

    # ── App ───────────────────────────────────────────────────────
    DATABASE_PATH: str = field(
        default_factory=lambda: os.getenv("DATABASE_PATH", "nyayaai.db")
    )
    MAX_CONVERSATION_HISTORY: int = field(
        default_factory=lambda: int(os.getenv("MAX_CONVERSATION_HISTORY", "10"))
    )
    LOG_LEVEL: str = field(
        default_factory=lambda: os.getenv("LOG_LEVEL", "INFO")
    )


settings = Settings()
