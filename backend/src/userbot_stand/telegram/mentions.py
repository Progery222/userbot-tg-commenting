"""On-mention LLM reply handler for group/channel chats.

Activation per account is opt-in via tag (default `mention-bot`).
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone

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


def attach_mention_handler(client: TelegramClient, account: Account) -> None:
    settings = get_settings()
    if settings.mention_auto_reply_tag and settings.mention_auto_reply_tag not in (
        account.tags or []
    ):
        return

    @client.on(events.NewMessage(incoming=True))
    async def on_mention(event: events.NewMessage.Event) -> None:
        if getattr(event, "is_private", False):
            return  # PM has its own handler
        if not getattr(event.message, "mentioned", False):
            return
        text = event.raw_text or ""
        if not text:
            return
        chat_id = str(getattr(event, "chat_id", "") or "")
        if not chat_id:
            return

        async with SessionLocal() as session:
            acc = await session.get(Account, account.id)
            if acc is None:
                return
            if acc.spam_restricted_until:
                until = acc.spam_restricted_until
                if until.tzinfo is None:
                    until = until.replace(tzinfo=timezone.utc)
                if until > datetime.now(timezone.utc):
                    return
            msg_limit = effective_limit(acc, "messages", settings)

        check = await check_quota(account.id, "messages", msg_limit)
        if not check.allowed:
            return
        per_chat = await check_quota(
            account.id,
            f"mention-chat:{chat_id}",
            settings.mention_auto_reply_max_per_chat,
        )
        if not per_chat.allowed:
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
                prompt_template=settings.mention_auto_reply_prompt,
                user_text=text,
                relevant_memory=[c.text for c in chunks],
                recent_dialog=recent,
                max_parts=2,
            )
            if not parts:
                return
            await humanized_send_messages(
                client,
                await event.get_input_chat(),
                parts,
                reply_to=event.message.id,
            )
            await incr_quota(account.id, "messages")
            await incr_quota(account.id, f"mention-chat:{chat_id}")
            await append_redis_message(
                account.id, role="mention", text=text, meta={"chat": chat_id}
            )
            for part in parts:
                await append_redis_message(
                    account.id,
                    role="self",
                    text=part,
                    meta={"chat": chat_id, "via": "mention"},
                )
        except Exception:
            logger.exception("Mention auto-reply failed for account %s", account.id)
