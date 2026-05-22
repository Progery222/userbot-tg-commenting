from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from telethon import events
from telethon.errors.rpcerrorlist import UserAlreadyParticipantError
from telethon.tl.functions.channels import JoinChannelRequest
from telethon.tl.functions.messages import ImportChatInviteRequest
from telethon.tl.types import PeerChannel

from userbot_stand.db.models import (
    Account,
    AccountJoinLog,
    AccountSession,
    AccountStatus,
    AuthStep,
    ClientProfile,
    CooldownScope,
    OutboundProxy,
    SystemEventType,
    TargetChannel,
    TargetType,
    TargetValidationStatus,
)
from userbot_stand.db.session import SessionLocal
from userbot_stand.schemas.entities import DetectedPostCreate
from userbot_stand.services.control_plane import (
    create_detected_post,
    get_account,
    log_event,
    mark_listener_state,
)
from userbot_stand.services.queue import QueueTopics, enqueue
from userbot_stand.telegram.humanization import (
    humanized_join_delay,
    humanized_send_message,
)
from userbot_stand.telegram.proxy_manager import StickySessionManager
from userbot_stand.telegram.rate_limiter import telethon_flood_guard

logger = logging.getLogger(__name__)

# Daily join limit per account (inclusive)
_DEFAULT_JOIN_DAILY_MIN = 5
_DEFAULT_JOIN_DAILY_MAX = 10


def _telegram_id_lookup_keys(telegram_channel_id: str) -> set[str]:
    """String forms to match Telethon chat_id vs DB ``telegram_channel_id``.

    Often stored as ``-100xxxxxxxxxx`` while ``event.chat_id`` may use the bare
    ``xxxxxxxxxx`` (or vice versa).
    """
    t = str(telegram_channel_id).strip()
    keys: set[str] = {t}
    if t.startswith("-100") and len(t) > 4 and t[4:].isdigit():
        keys.add(t[4:])
    if t.lstrip("-").isdigit():
        try:
            n = int(t)
            keys.add(str(n))
            s = str(n)
            if s.startswith("-100") and len(s) > 4 and s[4:].isdigit():
                keys.add(s[4:])
        except ValueError:
            pass
    return {k for k in keys if k}


def _event_chat_lookup_keys(event: events.NewMessage.Event) -> list[str]:
    ordered: list[str] = []
    chat_id = getattr(event, "chat_id", None)
    if chat_id is not None:
        s = str(chat_id)
        ordered.append(s)
        if s.startswith("-100") and len(s) > 4 and s[4:].isdigit():
            ordered.append(s[4:])
    peer = getattr(event, "peer_id", None)
    if isinstance(peer, PeerChannel):
        ordered.append(str(peer.channel_id))
    seen: set[str] = set()
    out: list[str] = []
    for k in ordered:
        if k and k not in seen:
            seen.add(k)
            out.append(k)
    return out


class CommentScenario:
    """Listens to target broadcast channels and queues comment drafts for new posts."""

    def __init__(self, sticky_manager: StickySessionManager | None = None) -> None:
        self.sticky_manager = sticky_manager or StickySessionManager()
        self._listeners: dict[UUID, Any] = {}

    async def _resolve_proxy(
        self, session: Any, account_id: UUID
    ) -> OutboundProxy | None:
        from userbot_stand.services.control_plane import get_bound_proxy

        return await get_bound_proxy(session, account_id)

    async def _get_profile(
        self, session: Any, account_id: UUID
    ) -> ClientProfile | None:
        from userbot_stand.services.control_plane import get_client_profile

        return await get_client_profile(session, account_id)

    async def _get_active_targets(self, session: Any) -> list[TargetChannel]:
        result = await session.execute(
            select(TargetChannel).where(
                TargetChannel.is_active.is_(True),
                TargetChannel.validation_status == TargetValidationStatus.valid,
            )
        )
        return list(result.scalars().all())

    async def start_for_account(
        self, account_id: UUID, targets: list[TargetChannel]
    ) -> None:
        async with SessionLocal() as session:
            account = await get_account(session, account_id)
            if account.status != AccountStatus.connected:
                logger.warning(
                    "Cannot start comment listener for %s: status=%s",
                    account_id,
                    account.status,
                )
                return
            profile = await self._get_profile(session, account_id)
            if profile is None or profile.locked_at is None:
                logger.warning(
                    "Cannot start comment listener for %s: profile missing or unlocked",
                    account_id,
                )
                return
            account_session = await session.get(AccountSession, account_id)
            if (
                account_session is None
                or account_session.auth_step != AuthStep.authorized
                or not account_session.session_blob
            ):
                logger.warning(
                    "Cannot start comment listener for %s: session not authorized",
                    account_id,
                )
                return
            proxy = await self._resolve_proxy(session, account_id)

        client = await self.sticky_manager.get_or_create_client(
            account=account,
            profile=profile,
            session_blob=account_session.session_blob,
            proxy=proxy,
        )

        channel_map: dict[str, TargetChannel] = {}
        for target in targets:
            for key in _telegram_id_lookup_keys(target.telegram_channel_id):
                channel_map[key] = target

        def _chat_ref(target):
            if target.username:
                return target.username
            raw = str(target.telegram_channel_id).strip()
            return int(raw) if raw.lstrip("-").isdigit() else raw

        chats = [_chat_ref(target) for target in targets]

        try:
            from userbot_stand.telegram.mentions import attach_mention_handler
            from userbot_stand.telegram.private_messages import attach_pm_handler

            attach_pm_handler(client, account)
            attach_mention_handler(client, account)
        except Exception:
            logger.exception("Failed to attach PM/mention handlers for account %s", account_id)

        # Фильтр по `out` вместо incoming=… в декораторе: надёжнее для megagroup / совместимости Telethon.
        @client.on(events.NewMessage(chats=chats))
        async def on_new_message(event: events.NewMessage.Event) -> None:
            if getattr(event.message, "out", False):
                return
            if getattr(event.message, "action", None) is not None:
                return
            target: TargetChannel | None = None
            for key in _event_chat_lookup_keys(event):
                target = channel_map.get(key)
                if target is not None:
                    break
            if target is None:
                for item in targets:
                    if item.username and f"@{item.username}".lstrip("@") == str(
                        getattr(event.chat, "username", "")
                    ):
                        target = item
                        break
            if target is None:
                return
            # discussion_group: только корни тредов (пост канала, from_id = PeerChannel).
            # group_chat: обычная группа / тест — реагируем на любое новое сообщение.
            if target.target_type == TargetType.discussion_group:
                from_id = getattr(event.message, "from_id", None)
                if not isinstance(from_id, PeerChannel):
                    return
            async with SessionLocal() as session:
                try:
                    import json as _json
                    raw = _json.loads(
                        _json.dumps(event.message.to_dict(), default=str)
                    )
                    post, created = await create_detected_post(
                        session,
                        DetectedPostCreate(
                            channel_id=target.id,
                            telegram_post_id=str(event.message.id),
                            discussion_message_id=str(event.message.id),
                            message_text=event.raw_text or "",
                            raw_payload=raw,
                        ),
                    )
                    if created:
                        await enqueue(
                            QueueTopics.draft_requests,
                            {
                                "post_id": str(post.id),
                                "channel_id": str(post.channel_id),
                            },
                        )
                except Exception:
                    logger.exception(
                        "Failed to process detected post in comment scenario"
                    )

        async with SessionLocal() as listener_session:
            await mark_listener_state(listener_session, account_id, running=True)
        self._listeners[account_id] = client
        logger.info(
            "CommentScenario listener started for account %s on %d targets",
            account_id,
            len(targets),
        )

    async def stop_for_account(self, account_id: UUID) -> None:
        await self.sticky_manager.disconnect(account_id)
        self._listeners.pop(account_id, None)
        async with SessionLocal() as session:
            await mark_listener_state(session, account_id, running=False)
        logger.info("CommentScenario listener stopped for account %s", account_id)

    @telethon_flood_guard(scope=CooldownScope.comment)
    async def send_comment(
        self,
        *,
        account: Account,
        profile: ClientProfile,
        account_session: AccountSession,
        proxy: OutboundProxy | None,
        discussion_entity: str,
        message: str,
        comment_to: int | None = None,
    ) -> Any:
        """Send a comment to a discussion thread with humanization and flood guard."""
        client = await self.sticky_manager.get_or_create_client(
            account=account,
            profile=profile,
            session_blob=account_session.session_blob,
            proxy=proxy,
        )
        result = await humanized_send_message(
            client,
            entity=discussion_entity,
            text=message,
            comment_to=comment_to,
        )
        return result


class JoinScenario:
    """Handles group/channel joins with strict daily rate limiting."""

    def __init__(
        self,
        sticky_manager: StickySessionManager | None = None,
        daily_min: int = _DEFAULT_JOIN_DAILY_MIN,
        daily_max: int = _DEFAULT_JOIN_DAILY_MAX,
    ) -> None:
        self.sticky_manager = sticky_manager or StickySessionManager()
        self.daily_min = daily_min
        self.daily_max = daily_max

    def _today_start(self) -> datetime:
        now = datetime.now(timezone.utc)
        return now.replace(hour=0, minute=0, second=0, microsecond=0)

    async def _count_today_joins(self, session: Any, account_id: UUID) -> int:
        today = self._today_start()
        result = await session.execute(
            select(func.count())
            .select_from(AccountJoinLog)
            .where(
                AccountJoinLog.account_id == account_id,
                AccountJoinLog.joined_at >= today,
            )
        )
        return result.scalar() or 0

    async def _record_join(
        self,
        session: Any,
        account_id: UUID,
        telegram_chat_id: str,
        chat_title: str | None,
        join_type: str,
    ) -> None:
        # Idempotent: AccountJoinLog has unique (account_id, telegram_chat_id);
        # second join of the same chat by the same account is silently skipped.
        existing_result = await session.execute(
            select(AccountJoinLog).where(
                AccountJoinLog.account_id == account_id,
                AccountJoinLog.telegram_chat_id == telegram_chat_id,
            )
        )
        if existing_result.scalar_one_or_none() is not None:
            return
        log = AccountJoinLog(
            account_id=account_id,
            telegram_chat_id=telegram_chat_id,
            chat_title=chat_title,
            join_type=join_type,
        )
        session.add(log)
        await log_event(
            session,
            event_type=SystemEventType.account_status_changed,
            message=f"Account joined {chat_title or telegram_chat_id}",
            entity_type="account",
            entity_id=str(account_id),
            payload={"chat_id": telegram_chat_id, "join_type": join_type},
        )
        await session.commit()

    async def can_join(self, account_id: UUID) -> bool:
        async with SessionLocal() as session:
            count = await self._count_today_joins(session, account_id)
            return count < self.daily_max

    @telethon_flood_guard(scope=CooldownScope.join)
    async def join_public(
        self,
        *,
        account: Account,
        profile: ClientProfile,
        account_session: AccountSession,
        proxy: OutboundProxy | None,
        username: str,
    ) -> Any:
        """Join a public channel/group by username or numeric id (idempotent)."""
        async with SessionLocal() as session:
            if not await self.can_join(account.id):
                raise RuntimeError(f"Daily join limit reached for account {account.id}")

        client = await self.sticky_manager.get_or_create_client(
            account=account,
            profile=profile,
            session_blob=account_session.session_blob,
            proxy=proxy,
        )
        await humanized_join_delay()
        # Normalize numeric IDs (e.g. "-1001234…") to int — Telethon's get_entity
        # treats numeric strings as usernames and fails. Real usernames stay strings.
        ref_raw = (username or "").strip().lstrip("@")
        target_ref: int | str = (
            int(ref_raw) if ref_raw.lstrip("-").isdigit() else ref_raw
        )
        entity = await client.get_entity(target_ref)
        try:
            result = await client(JoinChannelRequest(channel=entity))
        except UserAlreadyParticipantError:
            logger.info(
                "Account %s already participates in %s — treating as success",
                account.id,
                username,
            )
            result = entity

        async with SessionLocal() as session:
            await self._record_join(
                session,
                account.id,
                str(entity.id),
                getattr(entity, "title", None),
                "public",
            )
        logger.info("Account %s joined public channel %s", account.id, username)
        return result

    @telethon_flood_guard(scope=CooldownScope.join)
    async def join_private(
        self,
        *,
        account: Account,
        profile: ClientProfile,
        account_session: AccountSession,
        proxy: OutboundProxy | None,
        invite_link: str,
    ) -> Any:
        """Join a private group/channel by invite hash."""
        async with SessionLocal() as session:
            if not await self.can_join(account.id):
                raise RuntimeError(f"Daily join limit reached for account {account.id}")

        client = await self.sticky_manager.get_or_create_client(
            account=account,
            profile=profile,
            session_blob=account_session.session_blob,
            proxy=proxy,
        )
        await humanized_join_delay()
        # Extract hash from link like https://t.me/+XXXX or t.me/+XXXX
        invite_hash = invite_link.split("/")[-1].replace("+", "")
        try:
            result = await client(ImportChatInviteRequest(hash=invite_hash))
            chat_id = str(getattr(result, "id", invite_hash))
            chat_title = getattr(result, "title", None)
        except UserAlreadyParticipantError:
            logger.info(
                "Account %s already participates in invite %s — treating as success",
                account.id,
                invite_link,
            )
            result = None
            chat_id = invite_hash
            chat_title = None
        async with SessionLocal() as session:
            await self._record_join(session, account.id, chat_id, chat_title, "private")
        logger.info(
            "Account %s joined private group via invite %s", account.id, invite_link
        )
        return result
