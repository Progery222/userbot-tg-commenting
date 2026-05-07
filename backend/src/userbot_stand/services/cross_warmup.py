"""Cross-account warm-up: opener messages between accounts in the same farm.

Picks N opener pairs from connected accounts in `soft`/`ramp` warm-up tiers, asks
the LLM for a casual one-liner, and sends it from A to B. The recipient's existing
PM auto-reply handler (Phase 4.2) closes the loop and replies — building activity
graph data for both accounts.

Limits respected: daily `messages` quota per sender, sleep window, spam-restriction.
"""

from __future__ import annotations

import logging
import random
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select

from userbot_stand.config import get_settings
from userbot_stand.db.models import (
    Account,
    AccountSession,
    AccountStatus,
    AuthStep,
    ClientProfile,
    AccountProxyBinding,
    OutboundProxy,
)
from userbot_stand.db.session import SessionLocal
from userbot_stand.integrations.openai_client import generate_multi_reply
from userbot_stand.integrations.telegram_gateway import TelegramGateway
from userbot_stand.services.daily_limits import check_quota, increment as incr_quota
from userbot_stand.services.dialog_memory import append_redis_message
from userbot_stand.services.sleep_window import account_in_sleep_window
from userbot_stand.services.warmup import effective_limit, get_warmup_caps
from userbot_stand.telegram.humanization import humanized_send_messages

logger = logging.getLogger(__name__)


async def _eligible_warmup_accounts(session) -> list[Account]:
    settings = get_settings()
    res = await session.execute(
        select(Account).where(Account.status == AccountStatus.connected)
    )
    out: list[Account] = []
    for acc in res.scalars().all():
        caps = get_warmup_caps(acc, settings)
        if caps.tier in ("soft", "ramp"):
            out.append(acc)
    return out


async def _proxy_for(session, account_id: UUID) -> OutboundProxy | None:
    b = await session.execute(
        select(AccountProxyBinding).where(AccountProxyBinding.account_id == account_id)
    )
    binding = b.scalar_one_or_none()
    if not binding:
        return None
    p = await session.execute(
        select(OutboundProxy).where(OutboundProxy.id == binding.proxy_id)
    )
    return p.scalar_one_or_none()


async def _pair_send(sender: Account, receiver: Account) -> dict:
    """Send a single opener from sender → receiver. Returns a result dict."""
    if not receiver.telegram_user_id:
        return {"sender": str(sender.id), "skipped": "receiver has no telegram_user_id"}
    if account_in_sleep_window(sender):
        return {"sender": str(sender.id), "skipped": "sleep window"}
    if sender.spam_restricted_until:
        until = sender.spam_restricted_until
        if until.tzinfo is None:
            until = until.replace(tzinfo=timezone.utc)
        if until > datetime.now(timezone.utc):
            return {"sender": str(sender.id), "skipped": "spam-restricted"}

    settings = get_settings()
    msg_limit = effective_limit(sender, "messages", settings)
    quota = await check_quota(sender.id, "messages", msg_limit)
    if not quota.allowed:
        return {"sender": str(sender.id), "skipped": "daily message quota"}

    async with SessionLocal() as session:
        profile = (
            await session.execute(
                select(ClientProfile).where(ClientProfile.account_id == sender.id)
            )
        ).scalar_one_or_none()
        sess = (
            await session.execute(
                select(AccountSession).where(AccountSession.account_id == sender.id)
            )
        ).scalar_one_or_none()
        proxy = await _proxy_for(session, sender.id)
    if (
        profile is None
        or profile.locked_at is None
        or sess is None
        or sess.auth_step != AuthStep.authorized
        or not sess.session_blob
    ):
        return {"sender": str(sender.id), "skipped": "session not ready"}

    parts, _meta = await generate_multi_reply(
        prompt_template=(
            "Ты пишешь короткий вступительный месседж знакомому в Telegram. "
            "Один-два коротких живых сообщения, без формализма и эмодзи."
        ),
        user_text=f"Напиши открывашку диалога знакомому по имени {receiver.label}.",
        max_parts=2,
    )
    if not parts:
        return {"sender": str(sender.id), "skipped": "empty LLM output"}

    gateway = TelegramGateway()
    client = gateway.build_client(
        account=sender, profile=profile, session_blob=sess.session_blob, proxy=proxy
    )
    await client.connect()
    try:
        peer = await client.get_input_entity(int(receiver.telegram_user_id))
        await humanized_send_messages(client, peer, parts)
    finally:
        try:
            await client.disconnect()
        except Exception:
            pass

    await incr_quota(sender.id, "messages")
    for p in parts:
        await append_redis_message(
            sender.id, role="self", text=p, meta={"via": "cross-warmup", "to": str(receiver.id)}
        )
    return {
        "sender": str(sender.id),
        "receiver": str(receiver.id),
        "parts": len(parts),
        "preview": parts[0][:80],
    }


async def run_cross_warmup_round(max_pairs: int = 3) -> list[dict]:
    """Pick up to `max_pairs` (sender, receiver) tuples and send openers."""
    async with SessionLocal() as session:
        accounts = await _eligible_warmup_accounts(session)
    if len(accounts) < 2:
        return [{"skipped": "need ≥2 warm-up accounts", "available": len(accounts)}]

    pairs: list[tuple[Account, Account]] = []
    pool = list(accounts)
    random.shuffle(pool)
    for i in range(min(max_pairs, len(pool) // 2)):
        pairs.append((pool[2 * i], pool[2 * i + 1]))

    results: list[dict] = []
    for sender, receiver in pairs:
        try:
            results.append(await _pair_send(sender, receiver))
        except Exception as exc:
            logger.exception("cross-warmup pair failed")
            results.append({"sender": str(sender.id), "error": str(exc)})
    return results
