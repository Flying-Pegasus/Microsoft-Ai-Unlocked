"""
Webhook route — receives incoming WhatsApp messages from Twilio
and orchestrates the NyayaAI response pipeline.

Flow:
1. Twilio POST → parse incoming message (text or voice)
2. If voice → download audio → STT → get text
3. Load conversation history
4. Send to Azure OpenAI with legal system prompt
5. Save messages to DB
6. Reply via Twilio (text, and voice if input was voice)
7. Return empty TwiML immediately to avoid Twilio 15s timeout
"""

import logging
import os
import shutil
import uuid
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Form, Request, Response
from fastapi.responses import FileResponse
from twilio.twiml.messaging_response import MessagingResponse

from app.models.conversation import (
    clear_history,
    get_history,
    is_new_user,
    save_message,
)
from app.prompts.legal_system_prompt import WELCOME_MESSAGE, MENU_RESPONSES, DRAFT_PROMPTS
from app.services.openai_service import get_legal_response
from app.services.speech_service import speech_to_text, strip_markdown_for_tts, text_to_speech
from app.services.whatsapp_service import send_whatsapp_message, send_whatsapp_audio
from app.utils.audio import cleanup_temp_files, download_twilio_audio, ogg_to_wav, wav_to_ogg

logger = logging.getLogger(__name__)

router = APIRouter()

# Directory for TTS audio files served publicly
TTS_AUDIO_DIR = Path("tts_audio")
TTS_AUDIO_DIR.mkdir(exist_ok=True)


def _get_public_base_url() -> str:
    """Get the public base URL for serving audio files.
    
    Priority:
    1. PUBLIC_BASE_URL env var (explicit override)
    2. Azure Web App: WEBSITE_HOSTNAME (auto-detected)
    3. Fallback for local dev
    """
    if url := os.environ.get("PUBLIC_BASE_URL"):
        return url.rstrip("/")
    
    # Azure Web App Service sets WEBSITE_HOSTNAME
    if hostname := os.environ.get("WEBSITE_HOSTNAME"):
        return f"https://{hostname}"
    
    # Fallback for local development
    return "http://localhost:8000"


@router.get("/audio/{filename}")
async def serve_audio(filename: str):
    """Serve TTS audio files publicly so Twilio can fetch them."""
    file_path = TTS_AUDIO_DIR / filename
    if not file_path.exists():
        return Response(status_code=404, content="Not found")
    return FileResponse(str(file_path), media_type="audio/ogg")


# Greetings that trigger the welcome message instead of AI response
GREETING_WORDS = {
    "hi", "hello", "hey", "namaste", "namaskar", "helo", "hii",
    "start", "help", "menu", "hola",
    "नमस्ते", "नमस्कार", "हैलो", "हेलो",
}


def _is_greeting(text: str) -> bool:
    """Check if the message is a simple greeting."""
    return text.strip().lower().rstrip("!.,") in GREETING_WORDS


def _is_reset_command(text: str) -> bool:
    """Check if the user wants to reset conversation."""
    return text.strip().lower() in {"reset", "clear", "/reset", "/clear", "restart", "/restart"}


@router.post("/webhook")
async def whatsapp_webhook(
    background_tasks: BackgroundTasks,
    Body: str = Form(default=""),
    From: str = Form(default=""),
    NumMedia: str = Form(default="0"),
    MediaUrl0: str = Form(default=""),
    MediaContentType0: str = Form(default=""),
):
    """
    Main Twilio WhatsApp webhook endpoint.

    Immediately returns an empty TwiML response (to beat Twilio's 15s timeout),
    then processes the message and replies asynchronously via the Twilio REST API.
    """
    logger.info(
        "Incoming message from=%s, body='%s', media=%s, media_type=%s",
        From, Body[:100], NumMedia, MediaContentType0,
    )

    # Schedule the actual processing in the background
    background_tasks.add_task(
        _process_message,
        phone=From,
        body=Body,
        num_media=int(NumMedia),
        media_url=MediaUrl0,
        media_content_type=MediaContentType0,
    )

    # Return empty TwiML immediately — we'll reply via REST API
    twiml = MessagingResponse()
    return Response(content=str(twiml), media_type="application/xml")


async def _process_message(
    phone: str,
    body: str,
    num_media: int,
    media_url: str,
    media_content_type: str,
) -> None:
    """
    Process an incoming message end-to-end:
    - Handle voice if present
    - Run through OpenAI
    - Send response back via Twilio
    """
    temp_files = []  # Track temp files for cleanup

    try:
        user_text = body.strip()
        is_voice = False
        detected_lang = "hi-IN"

        # ── Handle voice message ──────────────────────────────────
        if num_media > 0 and "audio" in media_content_type:
            is_voice = True
            logger.info("Processing voice message from %s", phone)

            try:
                # Download and convert audio
                audio_bytes = await download_twilio_audio(media_url)
                wav_path = ogg_to_wav(audio_bytes)
                temp_files.append(wav_path)

                # Transcribe
                transcribed_text, detected_lang = speech_to_text(wav_path)

                if transcribed_text:
                    user_text = transcribed_text
                    logger.info("Voice transcribed: '%s' (lang=%s)", user_text[:80], detected_lang)
                else:
                    send_whatsapp_message(
                        phone,
                        "🎙️ I couldn't understand the voice message. "
                        "Could you please try again or type your question?"
                    )
                    return

            except Exception as e:
                logger.error("Voice processing error: %s", e)
                send_whatsapp_message(
                    phone,
                    "🎙️ There was a problem processing your voice message. "
                    "Please try sending a text message instead."
                )
                return

        # ── No text and no voice → ignore ─────────────────────────
        if not user_text:
            return

        # ── Handle reset command ──────────────────────────────────
        if _is_reset_command(user_text):
            clear_history(phone)
            send_whatsapp_message(
                phone,
                "🔄 Conversation cleared! You can start fresh.\n\n" + WELCOME_MESSAGE,
            )
            return

        # ── Handle greetings ──────────────────────────────────────
        if _is_greeting(user_text):
            send_whatsapp_message(phone, WELCOME_MESSAGE)
            save_message(phone, "user", user_text)
            save_message(phone, "assistant", WELCOME_MESSAGE)
            return

        # ── Handle numbered menu selections ───────────────────────
        menu_query = MENU_RESPONSES.get(user_text.strip())
        if menu_query:
            user_text = menu_query  # Replace with the expanded query

        # ── Handle draft shortcuts ────────────────────────────────
        lowered = user_text.strip().lower()
        draft_override = None
        if lowered in ("6",):
            # Already handled above via MENU_RESPONSES
            pass
        for keyword, prompt_key in [("draft fir", "fir"), ("draft consumer", "consumer"),
                                     ("draft rti", "rti"), ("draft notice", "notice"),
                                     ("fir draft", "fir"), ("consumer complaint draft", "consumer"),
                                     ("rti draft", "rti"), ("legal notice draft", "notice")]:
            if keyword in lowered:
                draft_override = DRAFT_PROMPTS[prompt_key]
                break

        # ── Main AI pipeline ──────────────────────────────────────
        # Get conversation history
        history = get_history(phone)

        # If draft override, prepend the draft instruction to the user message
        effective_message = user_text
        if draft_override:
            effective_message = f"[INSTRUCTION FOR THIS CONVERSATION: {draft_override}]\n\nUser says: {user_text}"

        # Get AI response
        ai_response = await get_legal_response(effective_message, history)

        # Save both messages to history
        save_message(phone, "user", user_text)
        save_message(phone, "assistant", ai_response)

        # ── Send text response ────────────────────────────────────
        send_whatsapp_message(phone, ai_response)

        # ── Send voice response (if input was voice) ──────────────
        if is_voice:
            try:
                # Clean text for TTS
                tts_text = strip_markdown_for_tts(ai_response)

                # Truncate for TTS (keep it under 2 min of speech ≈ 300 words)
                words = tts_text.split()
                if len(words) > 300:
                    tts_text = " ".join(words[:300]) + "... For the complete answer, please read the text message above."

                tts_wav = text_to_speech(tts_text, language=detected_lang)
                if tts_wav:
                    temp_files.append(tts_wav)

                    # Convert WAV → OGG for WhatsApp
                    tts_ogg = wav_to_ogg(tts_wav)

                    # Copy to public-serving directory with unique name
                    audio_id = uuid.uuid4().hex[:12]
                    public_ogg = TTS_AUDIO_DIR / f"{audio_id}.ogg"
                    shutil.move(tts_ogg, str(public_ogg))

                    # Send voice note via Twilio
                    base_url = _get_public_base_url()
                    audio_url = f"{base_url}/audio/{audio_id}.ogg"
                    logger.info("Sending TTS voice reply: %s", audio_url)
                    send_whatsapp_audio(phone, audio_url, body="🎙️ Voice reply:")

            except Exception as e:
                logger.error("TTS generation error: %s", e)

    except Exception as e:
        logger.error("Message processing error: %s", e)
        try:
            send_whatsapp_message(
                phone,
                "I'm sorry, something went wrong. Please try again. "
                "If the issue persists, call NALSA Helpline: 1800-11-0031 (toll-free)."
            )
        except Exception:
            logger.error("Failed to send error message to %s", phone)

    finally:
        # Clean up temporary audio files
        if temp_files:
            cleanup_temp_files(*temp_files)


@router.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "NyayaAI"}
