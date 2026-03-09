"""
Conversation model — SQLite-backed conversation history storage.
"""

import json
import sqlite3
import logging
from datetime import datetime, timezone
from pathlib import Path

from app.config import settings

logger = logging.getLogger(__name__)

DB_PATH = Path(settings.DATABASE_PATH)


def _get_connection() -> sqlite3.Connection:
    """Get a SQLite connection (creates DB + table if needed)."""
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("""
        CREATE TABLE IF NOT EXISTS conversations (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            phone       TEXT    NOT NULL,
            role        TEXT    NOT NULL,
            content     TEXT    NOT NULL,
            timestamp   TEXT    NOT NULL
        )
    """)
    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_phone ON conversations(phone)
    """)
    conn.commit()
    return conn


def save_message(phone: str, role: str, content: str) -> None:
    """
    Save a single message to the conversation history.

    Args:
        phone: User's WhatsApp phone number (e.g. "whatsapp:+91...")
        role: "user" or "assistant"
        content: Message text
    """
    conn = _get_connection()
    try:
        conn.execute(
            "INSERT INTO conversations (phone, role, content, timestamp) VALUES (?, ?, ?, ?)",
            (phone, role, content, datetime.now(timezone.utc).isoformat()),
        )
        conn.commit()
    except Exception as e:
        logger.error("Failed to save message: %s", e)
    finally:
        conn.close()


def get_history(phone: str) -> list[dict]:
    """
    Retrieve the recent conversation history for a phone number.

    Returns the last MAX_CONVERSATION_HISTORY messages as a list of
    {"role": ..., "content": ...} dicts suitable for OpenAI messages.
    """
    conn = _get_connection()
    try:
        cursor = conn.execute(
            """
            SELECT role, content FROM conversations
            WHERE phone = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (phone, settings.MAX_CONVERSATION_HISTORY),
        )
        rows = cursor.fetchall()
        # Rows come newest-first; reverse to chronological order
        return [{"role": row[0], "content": row[1]} for row in reversed(rows)]
    except Exception as e:
        logger.error("Failed to get history: %s", e)
        return []
    finally:
        conn.close()


def is_new_user(phone: str) -> bool:
    """Check if this phone number has any prior conversation."""
    conn = _get_connection()
    try:
        cursor = conn.execute(
            "SELECT COUNT(*) FROM conversations WHERE phone = ?",
            (phone,),
        )
        count = cursor.fetchone()[0]
        return count == 0
    except Exception as e:
        logger.error("Failed to check new user: %s", e)
        return True
    finally:
        conn.close()


def clear_history(phone: str) -> None:
    """Clear conversation history for a phone number (e.g., on /reset)."""
    conn = _get_connection()
    try:
        conn.execute("DELETE FROM conversations WHERE phone = ?", (phone,))
        conn.commit()
    except Exception as e:
        logger.error("Failed to clear history: %s", e)
    finally:
        conn.close()
