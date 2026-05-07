"""Private-message auto-reply handler.

Wires up an additional Telethon listener for `events.NewMessage(incoming=True)` that
fires only for one-on-one private chats. Uses RAG context, daily quotas, the global
rate limiter and the multi-part LLM reply pipeline.

Activation per account is opt-in via a configurable tag (default `pm-bot`).
"""

from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from telethon import TelegramClient, events

from userbot_stand.config import get_settings
from userbot_stand.db.models import Account
from userbot_stand.db.session import SessionLocal
from userbot_stand.integrations.openai_client import (
    OpenAIEmbeddingClient,
    generate_multi_reply,
)
from userbot_stand.services.daily_limits import check_quota, increment as incr_quota
from userbot_stand.services.dialog_memory import (
    append_redis_message,
    load_redis_buffer,
    retrieve_relevant,
)
from userbot_stand.services.warmup import effective_limit
from userbot_stand.telegram.humanization import humanized_send_messages

logger = logging.getLogger(__name__)


def attach_pm_handler(client: TelegramClient, account: Account) -> None:
    """Register an `events.NewMessage(incoming=True)` handler that auto-replies in PMs."""
    settings = get_settings()
    if settings.pm_auto_reply_tag and settings.pm_auto_reply_tag not in (
        account.tags or []
    ):
        return  # account hasn't opted in via tag

    @client.on(events.NewMessage(incoming=True))
    async def on_pm(event: events.NewMessage.Event) -> None:
        if not getattr(event, "is_private", False):
            return
        peer_id = str(getattr(event, "chat_id", "") or getattr(event, "sender_id", ""))
        if not peer_id:
            return
        text = event.raw_text or ""
        if not text:
            return

        async with SessionLocal() as session:
            acc = await session.get(Account, account.id)
            if acc is None:
                return
            if acc.spam_restricted_until:
                from datetime import datetime, timezone

                until = acc.spam_restricted_until
                if until.tzinfo is None:
                    until = until.replace(tzinfo=timezone.utc)
                if until > datetime.now(timezone.utc):
                    return
            msg_limit = effective_limit(acc, "messages", settings)

        check = await check_quota(account.id, "messages", msg_limit)
        if not check.allowed:
            logger.info(
                "PM auto-reply skipped for account %s: daily quota %s/%s",
                account.id, check.current, check.limit,
            )
            return

        turn_check = await check_quota(
            account.id, f"pm-turns:{peer_id}", settings.pm_auto_reply_max_turns
        )
        if not turn_check.allowed:
            return

        try:
            embedder = OpenAIEmbeddingClient()
            query_vec = await embedder.embed(text)
            async with SessionLocal() as session:
                chunks = await retrieve_relevant(
                    session,
                    account_id=account.id,
                    query_embedding=query_vec,
                    k=4,
                )
            buffer = await load_redis_buffer(account.id)
            recent = [
                {"role": m.get("role", "user"), "text": m.get("text", "")}
                for m in buffer[-10:]
            ]
            parts, _meta = await generate_multi_reply(
                prompt_template=settings.pm_auto_reply_prompt,
                user_text=text,
                relevant_memory=[c.text for c in chunks],
                recent_dialog=recent,
                max_parts=3,
            )
            if not parts:
                return
            await humanized_send_messages(client, await event.get_input_chat(), parts)
            await incr_quota(account.id, "messages")
            await incr_quota(account.id, f"pm-turns:{peer_id}")
            await append_redis_message(
                account.id, role="peer", text=text, meta={"peer": peer_id}
            )
            for part in parts:
                await append_redis_message(
                    account.id, role="self", text=part, meta={"peer": peer_id, "via": "pm"}
                )
        except Exception:
            logger.exception("PM auto-reply failed for account %s", account.id)
