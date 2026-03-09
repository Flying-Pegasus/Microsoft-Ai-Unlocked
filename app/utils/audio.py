"""
Audio utilities — download Twilio voice notes and convert between formats.

Twilio sends voice messages as OGG/Opus. Azure Speech SDK needs WAV (PCM 16-bit).
We use pydub (backed by ffmpeg) for conversion.
"""

import io
import logging
import tempfile
from pathlib import Path

import httpx
from pydub import AudioSegment

from app.config import settings

logger = logging.getLogger(__name__)


async def download_twilio_audio(media_url: str) -> bytes:
    """
    Download audio from a Twilio media URL (requires basic auth).

    Returns:
        Raw audio bytes (typically OGG/Opus format).
    """
    async with httpx.AsyncClient() as client:
        response = await client.get(
            media_url,
            auth=(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN),
            follow_redirects=True,
        )
        response.raise_for_status()
        logger.info("Downloaded audio: %d bytes", len(response.content))
        return response.content


def ogg_to_wav(ogg_bytes: bytes) -> str:
    """
    Convert OGG/Opus audio bytes to a WAV file (16kHz, mono, 16-bit PCM).

    Returns:
        Path to the temporary WAV file.
    """
    audio = AudioSegment.from_file(io.BytesIO(ogg_bytes), format="ogg")
    audio = audio.set_frame_rate(16000).set_channels(1).set_sample_width(2)

    tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    audio.export(tmp.name, format="wav")
    tmp.close()
    logger.info("Converted OGG → WAV: %s", tmp.name)
    return tmp.name


def wav_to_ogg(wav_path: str) -> str:
    """
    Convert a WAV file to OGG/Opus for sending back via WhatsApp.

    Returns:
        Path to the temporary OGG file.
    """
    audio = AudioSegment.from_wav(wav_path)

    tmp = tempfile.NamedTemporaryFile(suffix=".ogg", delete=False)
    audio.export(tmp.name, format="ogg", codec="libopus")
    tmp.close()
    logger.info("Converted WAV → OGG: %s", tmp.name)
    return tmp.name


def cleanup_temp_files(*paths: str) -> None:
    """Remove temporary audio files."""
    for p in paths:
        try:
            Path(p).unlink(missing_ok=True)
        except Exception as e:
            logger.warning("Failed to clean up %s: %s", p, e)
