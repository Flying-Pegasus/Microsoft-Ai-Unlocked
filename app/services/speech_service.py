"""
Azure Speech Service — Speech-to-Text (STT) and Text-to-Speech (TTS).

Uses Azure Cognitive Speech SDK with Hindi and English support.
Free tier: 5 hours STT + 0.5M characters TTS per month.
"""

import logging
import tempfile
from pathlib import Path

import azure.cognitiveservices.speech as speechsdk

from app.config import settings

logger = logging.getLogger(__name__)


def _get_speech_config() -> speechsdk.SpeechConfig:
    """Create a SpeechConfig from settings."""
    config = speechsdk.SpeechConfig(
        subscription=settings.AZURE_SPEECH_KEY,
        region=settings.AZURE_SPEECH_REGION,
    )
    return config


def speech_to_text(wav_path: str) -> tuple[str, str]:
    """
    Transcribe a WAV file to text using Azure Speech STT.
    Auto-detects between Hindi and English.

    Args:
        wav_path: Path to a WAV file (16kHz, mono, 16-bit PCM).

    Returns:
        Tuple of (transcribed_text, detected_language_code).
        On failure, returns ("", "").
    """
    try:
        speech_config = _get_speech_config()

        # Auto-detect between Hindi and English
        auto_detect_config = speechsdk.languageconfig.AutoDetectSourceLanguageConfig(
            languages=["hi-IN", "en-IN"]
        )

        audio_config = speechsdk.audio.AudioConfig(filename=wav_path)

        recognizer = speechsdk.SpeechRecognizer(
            speech_config=speech_config,
            auto_detect_source_language_config=auto_detect_config,
            audio_config=audio_config,
        )

        result = recognizer.recognize_once()

        if result.reason == speechsdk.ResultReason.RecognizedSpeech:
            # Get detected language
            auto_detect_result = speechsdk.AutoDetectSourceLanguageResult(result)
            detected_lang = auto_detect_result.language
            logger.info(
                "STT success — lang=%s, text='%s...'",
                detected_lang,
                result.text[:80],
            )
            return result.text, detected_lang

        elif result.reason == speechsdk.ResultReason.NoMatch:
            logger.warning("STT: No speech recognized in audio")
            return "", ""

        elif result.reason == speechsdk.ResultReason.Canceled:
            cancellation = result.cancellation_details
            logger.error(
                "STT canceled: reason=%s, detail=%s",
                cancellation.reason,
                cancellation.error_details,
            )
            return "", ""

        return "", ""

    except Exception as e:
        logger.error("STT error: %s", e)
        return "", ""


def text_to_speech(text: str, language: str = "hi-IN") -> str | None:
    """
    Convert text to speech using Azure TTS with neural voices.

    Args:
        text: Text to synthesize.
        language: Language code — "hi-IN" for Hindi, "en-IN" for English.

    Returns:
        Path to the generated WAV file, or None on failure.
    """
    try:
        speech_config = _get_speech_config()

        # Select voice based on language
        voice_map = {
            "hi-IN": "hi-IN-SwaraNeural",     # Female Hindi voice
            "en-IN": "en-IN-NeerjaNeural",     # Female Indian English voice
            "en-US": "en-IN-NeerjaNeural",     # Fallback
        }
        voice_name = voice_map.get(language, "hi-IN-SwaraNeural")
        speech_config.speech_synthesis_voice_name = voice_name

        # Output to a temp WAV file
        tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
        tmp.close()

        audio_config = speechsdk.audio.AudioOutputConfig(filename=tmp.name)

        synthesizer = speechsdk.SpeechSynthesizer(
            speech_config=speech_config,
            audio_config=audio_config,
        )

        result = synthesizer.speak_text(text)

        if result.reason == speechsdk.ResultReason.SynthesizingAudioCompleted:
            logger.info("TTS success — voice=%s, file=%s", voice_name, tmp.name)
            return tmp.name

        elif result.reason == speechsdk.ResultReason.Canceled:
            cancellation = result.cancellation_details
            logger.error(
                "TTS canceled: reason=%s, detail=%s",
                cancellation.reason,
                cancellation.error_details,
            )
            # Clean up
            Path(tmp.name).unlink(missing_ok=True)
            return None

        return None

    except Exception as e:
        logger.error("TTS error: %s", e)
        return None


def strip_markdown_for_tts(text: str) -> str:
    """
    Remove markdown formatting from text before sending to TTS.
    WhatsApp uses *bold*, _italic_, etc. which shouldn't be spoken.
    """
    import re

    # Remove WhatsApp/markdown formatting
    text = re.sub(r"\*\*(.*?)\*\*", r"\1", text)  # **bold**
    text = re.sub(r"\*(.*?)\*", r"\1", text)       # *bold*
    text = re.sub(r"_(.*?)_", r"\1", text)         # _italic_
    text = re.sub(r"~(.*?)~", r"\1", text)         # ~strikethrough~
    text = re.sub(r"`(.*?)`", r"\1", text)         # `code`

    # Remove emoji (optional — some TTS handles them poorly)
    emoji_pattern = re.compile(
        "["
        "\U0001F600-\U0001F64F"
        "\U0001F300-\U0001F5FF"
        "\U0001F680-\U0001F6FF"
        "\U0001F1E0-\U0001F1FF"
        "\U00002702-\U000027B0"
        "\U000024C2-\U0001F251"
        "\U0000200d"
        "\U0000fe0f"
        "\u2640-\u2642"
        "\u2600-\u2B55"
        "\u23cf"
        "\u23e9"
        "\u231a"
        "\ufe0f"
        "\u3030"
        "⚖️📋📞✅⚠️📝🛒🏠📄👔🙏"
        "]+",
        flags=re.UNICODE,
    )
    text = emoji_pattern.sub("", text)

    # Clean up multiple spaces / newlines
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r" {2,}", " ", text)

    return text.strip()
