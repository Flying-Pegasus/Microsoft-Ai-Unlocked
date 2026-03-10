"""
LLM Service — supports Google Gemini (FREE), Azure OpenAI, and direct OpenAI API.

Picks provider based on LLM_PROVIDER env var ("gemini", "azure", or "openai").
"""

import logging
import time
from app.config import settings
from app.prompts.legal_system_prompt import SYSTEM_PROMPT

logger = logging.getLogger(__name__)

# Fallback model chain for Gemini (tried in order when rate-limited)
GEMINI_FALLBACK_MODELS = [
    "gemini-2.0-flash",
    "gemini-2.0-flash-lite",
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
]


# ── Provider: Google Gemini ───────────────────────────────────────
def _call_gemini(messages: list[dict]) -> str:
    """Call Google Gemini API with retry and model fallback."""
    from google import genai
    from google.genai import errors as genai_errors

    client = genai.Client(api_key=settings.GEMINI_API_KEY)

    # Gemini uses a different message format — convert from OpenAI format
    # System instruction is passed separately
    gemini_contents = []
    for msg in messages:
        if msg["role"] == "system":
            continue  # handled via system_instruction
        role = "user" if msg["role"] == "user" else "model"
        gemini_contents.append({"role": role, "parts": [{"text": msg["content"]}]})

    config = {
        "system_instruction": SYSTEM_PROMPT,
        "temperature": 0.4,
        "max_output_tokens": 800,
        "top_p": 0.9,
    }

    # Build model list: configured model first, then fallbacks
    models_to_try = [settings.GEMINI_MODEL]
    for m in GEMINI_FALLBACK_MODELS:
        if m not in models_to_try:
            models_to_try.append(m)

    last_error = None
    for model_name in models_to_try:
        # Retry up to 3 times per model with exponential backoff
        for attempt in range(3):
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=gemini_contents,
                    config=config,
                )
                if attempt > 0 or model_name != settings.GEMINI_MODEL:
                    logger.info("Gemini succeeded with model=%s attempt=%d", model_name, attempt + 1)
                return response.text

            except genai_errors.ClientError as e:
                last_error = e
                if "429" in str(e) or "RESOURCE_EXHAUSTED" in str(e):
                    wait = min(2 ** attempt * 5, 30)  # 5s, 10s, 20s
                    logger.warning(
                        "Gemini rate limit (model=%s, attempt=%d/%d), waiting %ds...",
                        model_name, attempt + 1, 3, wait,
                    )
                    time.sleep(wait)
                else:
                    raise  # Non-rate-limit error, don't retry
            except Exception:
                raise  # Unexpected error, don't retry

        logger.warning("All retries exhausted for model=%s, trying next fallback...", model_name)

    # All models and retries exhausted
    raise last_error or RuntimeError("All Gemini models exhausted")


# ── Provider: OpenAI / Azure OpenAI ──────────────────────────────
def _call_openai(messages: list[dict]) -> str:
    """Call OpenAI or Azure OpenAI API."""
    from openai import AzureOpenAI, OpenAI

    provider = settings.LLM_PROVIDER.lower()

    if provider == "openai":
        client = OpenAI(api_key=settings.OPENAI_API_KEY)
        model = settings.OPENAI_MODEL
    else:
        client = AzureOpenAI(
            azure_endpoint=settings.AZURE_OPENAI_ENDPOINT,
            api_key=settings.AZURE_OPENAI_API_KEY,
            api_version=settings.AZURE_OPENAI_API_VERSION,
        )
        model = settings.AZURE_OPENAI_DEPLOYMENT

    response = client.chat.completions.create(
        model=model,
        messages=messages,
        temperature=0.4,
        max_tokens=1024,
        top_p=0.9,
    )

    result = response.choices[0].message.content
    logger.info(
        "OpenAI response — tokens: prompt=%s, completion=%s",
        response.usage.prompt_tokens,
        response.usage.completion_tokens,
    )
    return result


# ── Main entry point ─────────────────────────────────────────────
async def get_legal_response(
    user_message: str,
    conversation_history: list[dict],
) -> str:
    """
    Send a user message (with conversation history) to the configured LLM
    and return the assistant's response.

    Args:
        user_message: The latest message from the user.
        conversation_history: List of previous {"role": ..., "content": ...} dicts.

    Returns:
        The assistant's reply as a string.
    """
    # Build the messages array (OpenAI format — converted for Gemini internally)
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages.extend(conversation_history)
    messages.append({"role": "user", "content": user_message})

    provider = settings.LLM_PROVIDER.lower()

    try:
        if provider == "gemini":
            return _call_gemini(messages)
        else:
            return _call_openai(messages)

    except Exception as e:
        logger.error("LLM error (%s): %s", provider, e)
        return (
            "I'm sorry, I'm having trouble processing your request right now. "
            "Please try again in a moment. If the issue persists, you can call "
            "the NALSA Helpline at 1800-11-0031 (toll-free) for free legal guidance."
        )
