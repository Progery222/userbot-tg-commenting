from __future__ import annotations

import asyncio
import logging
import random
from typing import Any

from telethon import TelegramClient

from userbot_stand.config import get_settings
from userbot_stand.services.global_rate import acquire as acquire_global_slot

logger = logging.getLogger(__name__)

# Human typing speed: 150-200 chars per minute => 2.5-3.33 chars per second
_TYPING_SPEED_CPM_MEAN = 6000.0
_TYPING_SPEED_CPM_STD = 200.0

# Min/max bounds for typing duration in seconds
_MIN_TYPING_SECONDS = 1.5
_MAX_TYPING_SECONDS = 120.0

# Jitter between sequential actions (seconds)
_BATCH_DELAY_MIN = 0.0
_BATCH_DELAY_MAX = 0.3


def _gaussian_duration_for_text(
    text: str,
    *,
    cpm_mean: float = _TYPING_SPEED_CPM_MEAN,
    cpm_std: float = _TYPING_SPEED_CPM_STD,
) -> float:
    """Compute a realistic typing duration based on text length and Gaussian noise."""
    length = len(text)
    if length == 0:
        return _MIN_TYPING_SECONDS
    # Sample a random CPM from normal distribution, clamp to realistic range
    cpm = random.gauss(cpm_mean, cpm_std)
    cpm = max(100.0, min(300.0, cpm))
    seconds = (length / cpm) * 60.0
    # Add small per-char jitter
    seconds += random.gauss(0.0, 0.3)
    return float(max(_MIN_TYPING_SECONDS, min(_MAX_TYPING_SECONDS, seconds)))


async def randomized_delay(
    min_seconds: float = _BATCH_DELAY_MIN, max_seconds: float = _BATCH_DELAY_MAX
) -> None:
    """Sleep for a random duration between sequential actions."""
    delay = random.uniform(min_seconds, max_seconds)
    await asyncio.sleep(delay)


def _normalize_entity(entity: Any) -> Any:
    """Telethon's `client.action`/`send_message` resolve string entities as username first.
    Числовые id вида `"-1003730167261"` усерналмами не являются, и без преобразования
    в int Telethon уходит в ResolveUsernameRequest и падает с "Cannot find any entity".
    """
    if isinstance(entity, str):
        s = entity.strip()
        if s and (s.lstrip("-").isdigit()):
            return int(s)
    return entity


async def typing_action(
    client: TelegramClient,
    entity: Any,
    text: str,
    *,
    cpm_mean: float = _TYPING_SPEED_CPM_MEAN,
    cpm_std: float = _TYPING_SPEED_CPM_STD,
) -> None:
    """Show 'typing' status for a human-like duration calculated from text length.

    Если у аккаунта нет прав печатать в этом entity (например, это broadcast-канал
    и мы не его админ — типичный кейс при `comment_to`), просто паузим без typing-action,
    чтобы не падать на `ChatAdminRequiredError` / `SetTypingRequest`.
    """
    duration = _gaussian_duration_for_text(text, cpm_mean=cpm_mean, cpm_std=cpm_std)
    logger.debug("Typing action for %.1fs (text length=%d)", duration, len(text))
    try:
        async with client.action(_normalize_entity(entity), "typing"):
            await asyncio.sleep(duration)
    except Exception as exc:  # noqa: BLE001
        logger.debug("typing-action skipped (%s); falling back to plain sleep", exc)
        await asyncio.sleep(duration)


async def humanized_send_message(
    client: TelegramClient,
    entity: Any,
    text: str,
    *,
    comment_to: int | None = None,
    reply_to: int | None = None,
    link_preview: bool = True,
    parse_mode: str | None = None,
    silent: bool = False,
    cpm_mean: float = _TYPING_SPEED_CPM_MEAN,
    cpm_std: float = _TYPING_SPEED_CPM_STD,
    pre_delay: tuple[float, float] = (_BATCH_DELAY_MIN, _BATCH_DELAY_MAX),
    send_read_ack: bool = True,
    **kwargs: Any,
) -> Any:
    """Send a message with human-like typing simulation and randomized pre-delay.

    Args:
        client: Active TelegramClient instance.
        entity: Target chat/channel/user entity.
        text: Message text.
        comment_to: Post message ID for thread comments (Telethon >=1.24).
        reply_to: Message ID to reply to.
        link_preview: Whether to include link preview.
        parse_mode: Markdown/HTML parsing mode.
        silent: Send silently.
        cpm_mean: Mean characters-per-minute for typing simulation.
        cpm_std: Standard deviation of CPM.
        pre_delay: (min, max) seconds to wait before typing.
        send_read_ack: Mark the chat as read before simulating typing (antispam UX).
        **kwargs: Extra arguments forwarded to client.send_message.

    Returns:
        The sent Message object.
    """
    entity = _normalize_entity(entity)
    if send_read_ack:
        try:
            await client.send_read_acknowledge(entity)
        except Exception:  # noqa: BLE001
            logger.debug("send_read_acknowledge skipped", exc_info=True)

    min_delay, max_delay = pre_delay
    await asyncio.sleep(random.uniform(min_delay, max_delay))

    await typing_action(client, entity, text, cpm_mean=cpm_mean, cpm_std=cpm_std)

    settings = get_settings()
    await acquire_global_slot(
        "tg:send",
        max_per_second=settings.global_msg_per_second,
        max_per_minute=settings.global_msg_per_minute,
    )

    result = await client.send_message(
        entity=entity,
        message=text,
        comment_to=comment_to,
        reply_to=reply_to,
        link_preview=link_preview,
        parse_mode=parse_mode,
        silent=silent,
        **kwargs,
    )
    logger.info("Humanized message sent to %s (len=%d)", entity, len(text))
    return result


async def humanized_send_messages(
    client: TelegramClient,
    entity: Any,
    parts: list[str],
    *,
    comment_to: int | None = None,
    reply_to: int | None = None,
    inter_part_delay: tuple[float, float] = (1.5, 5.0),
    **kwargs: Any,
) -> list[Any]:
    """Send several short messages in sequence to imitate human-like writing rhythm."""
    sent: list[Any] = []
    for index, text in enumerate(parts):
        if not text:
            continue
        if index > 0:
            await asyncio.sleep(random.uniform(*inter_part_delay))
        result = await humanized_send_message(
            client,
            entity,
            text,
            comment_to=comment_to if index == 0 else None,
            reply_to=reply_to if index == 0 else None,
            **kwargs,
        )
        sent.append(result)
    return sent


async def humanized_join_delay() -> None:
    """Randomized delay before joining a group/channel to avoid burst patterns."""
    delay = random.uniform(5.0, 20.0)
    await asyncio.sleep(delay)
