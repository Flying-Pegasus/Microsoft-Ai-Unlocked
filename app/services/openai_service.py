"""
LLM Service — supports Google Gemini (FREE), Azure OpenAI, and direct OpenAI API.

Picks provider based on LLM_PROVIDER env var ("gemini", "azure", or "openai").
"""

import logging
from app.config import settings
from app.prompts.legal_system_prompt import SYSTEM_PROMPT

logger = logging.getLogger(__name__)


# ── Provider: Google Gemini ───────────────────────────────────────
def _call_gemini(messages: list[dict]) -> str:
    """Call Google Gemini API."""
    from google import genai

    client = genai.Client(api_key=settings.GEMINI_API_KEY)

    # Gemini uses a different message format — convert from OpenAI format
    # System instruction is passed separately
    gemini_contents = []
    for msg in messages:
        if msg["role"] == "system":
            continue  # handled via system_instruction
        role = "user" if msg["role"] == "user" else "model"
        gemini_contents.append({"role": role, "parts": [{"text": msg["content"]}]})

    response = client.models.generate_content(
        model=settings.GEMINI_MODEL,
        contents=gemini_contents,
        config={
            "system_instruction": SYSTEM_PROMPT,
            "temperature": 0.4,
            "max_output_tokens": 800,
            "top_p": 0.9,
        },
    )

    return response.text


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
