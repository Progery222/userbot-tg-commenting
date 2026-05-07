"""Critical alerts to a Telegram chat through a separate Bot-API token.

Throttled per (event_type, entity_id) to avoid spamming when the same incident
fires repeatedly within a short window.
"""

from __future__ import annotations

import logging

import httpx

from userbot_stand.config import get_settings
from userbot_stand.services import queue

logger = logging.getLogger(__name__)

# Events that always raise an alert regardless of level.
_CRITICAL_EVENT_TYPES = {
    "account_revoked",
    "system_error",
}

_LONG_FLOOD_THRESHOLD_SECONDS = 3600  # 1 hour
_THROTTLE_TTL_SECONDS = 600  # 10 minutes


def _should_alert(event_type: str, level: str, payload: dict | None) -> bool:
    if level == "error":
        return True
    if event_type in _CRITICAL_EVENT_TYPES:
        return True
    if event_type == "flood_wait":
        wait = (payload or {}).get("wait_seconds")
        if isinstance(wait, (int, float)) and wait >= _LONG_FLOOD_THRESHOLD_SECONDS:
            return True
    return False


async def maybe_alert(
    *,
    event_type: str,
    level: str,
    message: str,
    entity_type: str | None = None,
    entity_id: str | None = None,
    payload: dict | None = None,
) -> None:
    if not _should_alert(event_type, level, payload):
        return
    settings = get_settings()
    if not settings.alerts_bot_token or not settings.alerts_chat_id:
        return

    throttle_key = f"alert:throttle:{event_type}:{entity_id or 'global'}"
    redis = queue.get_redis()
    if not await redis.set(throttle_key, "1", ex=_THROTTLE_TTL_SECONDS, nx=True):
        return  # already alerted recently — keep silent

    text_lines = [
        f"🚨 *{event_type.upper()}* ({level})",
        message,
    ]
    if entity_type and entity_id:
        text_lines.append(f"_{entity_type} {entity_id}_")
    text = "\n".join(text_lines)

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            await client.post(
                f"https://api.telegram.org/bot{settings.alerts_bot_token}/sendMessage",
                json={
                    "chat_id": settings.alerts_chat_id,
                    "text": text,
                    "parse_mode": "Markdown",
                },
            )
    except Exception as exc:
        logger.warning("Alert delivery failed: %s", exc)
