"""
WhatsApp / Twilio service — sending messages and media via Twilio API.
"""

import logging
from twilio.rest import Client
from app.config import settings

logger = logging.getLogger(__name__)

# Initialize Twilio client
twilio_client = Client(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)


def send_whatsapp_message(to: str, body: str) -> None:
    """
    Send a text message to a WhatsApp user via Twilio.

    Args:
        to: Recipient phone in Twilio format, e.g. "whatsapp:+919999999999"
        body: Message text (max ~4096 chars for WhatsApp)
    """
    try:
        # Twilio WhatsApp sandbox has a 1600 char limit per message
        chunks = _split_message(body, max_length=1500)
        for i, chunk in enumerate(chunks):
            if i > 0:
                import time
                time.sleep(1)  # Small delay between chunks to preserve order
            message = twilio_client.messages.create(
                from_=f"whatsapp:{settings.TWILIO_WHATSAPP_NUMBER}",
                to=to,
                body=chunk,
            )
            logger.info("Sent WhatsApp text message SID: %s (chunk %d/%d)", message.sid, i + 1, len(chunks))
    except Exception as e:
        logger.error("Failed to send WhatsApp message: %s", e)


def send_whatsapp_audio(to: str, media_url: str, body: str = "") -> None:
    """
    Send an audio message to a WhatsApp user via Twilio.

    Args:
        to: Recipient phone in Twilio format.
        media_url: Publicly accessible URL of the audio file.
        body: Optional text body alongside the audio.
    """
    try:
        message = twilio_client.messages.create(
            from_=f"whatsapp:{settings.TWILIO_WHATSAPP_NUMBER}",
            to=to,
            body=body or "",
            media_url=[media_url],
        )
        logger.info("Sent WhatsApp audio message SID: %s", message.sid)
    except Exception as e:
        logger.error("Failed to send WhatsApp audio: %s", e)


def _split_message(text: str, max_length: int = 1500) -> list[str]:
    """
    Split a long message into chunks, trying to break at newlines.
    """
    if len(text) <= max_length:
        return [text]

    chunks = []
    while text:
        if len(text) <= max_length:
            chunks.append(text)
            break

        # Try to split at the last newline before max_length
        split_idx = text.rfind("\n", 0, max_length)
        if split_idx == -1:
            # No newline found; split at a space
            split_idx = text.rfind(" ", 0, max_length)
        if split_idx == -1:
            # No space either; hard split
            split_idx = max_length

        chunks.append(text[:split_idx])
        text = text[split_idx:].lstrip("\n")

    return chunks
