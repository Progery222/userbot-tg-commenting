from __future__ import annotations

import asyncio
import logging
import socket
from datetime import timedelta
from datetime import timezone
from uuid import UUID

from sqlalchemy import select
from telethon.errors.rpcerrorlist import FloodWaitError

from userbot_stand.config import get_settings
from userbot_stand.db.models import (
    Account,
    AccountProxyBinding,
    AccountStatus,
    AuthStep,
    ClientProfile,
    CommentDraft,
    CooldownScope,
    EventLevel,
    OutboundProxy,
    PublishJob,
    PublishJobStatus,
    SystemEventType,
    TargetChannel,
    TargetValidationStatus,
    utcnow,
)
from userbot_stand.db.session import SessionLocal
from userbot_stand.integrations.telegram_gateway import TelegramGateway
from userbot_stand.services.control_plane import (
    complete_account_authorization,
    create_cooldown,
    get_account,
    get_account_session,
    log_event,
    mark_account_revoked,
    mark_auth_failed,
    mark_auth_password_required,
    mark_listener_state,
    mark_publish_job_failed,
    mark_publish_job_locked,
    record_auth_code_requested,
    reconcile_stale_publish_jobs,
    release_expired_cooldowns,
    try_reassign_publish_after_flood,
)
from userbot_stand.services import queue
from userbot_stand.services.daily_limits import (
    bump_flood_streak,
    check_quota,
    increment as incr_quota,
    reset_flood_streak,
)
from userbot_stand.services.queue import QueueTopics, dequeue
from userbot_stand.services.sleep_window import account_in_sleep_window
from userbot_stand.services.warmup import effective_limit
from userbot_stand.telegram.fatal_auth import is_fatal_session_error
from userbot_stand.telegram.rate_limiter import AccountCooldownError
from userbot_stand.telegram.scenarios import CommentScenario, JoinScenario


WORKER_ID = f"{socket.gethostname()}-telegram-worker"

logger = logging.getLogger(__name__)


def _as_aware(value):
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


async def _resolve_proxy(session, account_id: UUID) -> OutboundProxy | None:
    binding_result = await session.execute(
        select(AccountProxyBinding).where(AccountProxyBinding.account_id == account_id)
    )
    binding = binding_result.scalar_one_or_none()
    if not binding:
        return None
    result = await session.execute(
        select(OutboundProxy).where(OutboundProxy.id == binding.proxy_id)
    )
    return result.scalar_one_or_none()


async def _get_profile(session, account_id: UUID) -> ClientProfile | None:
    result = await session.execute(
        select(ClientProfile).where(ClientProfile.account_id == account_id)
    )
    return result.scalar_one_or_none()


async def _get_active_targets(session) -> list[TargetChannel]:
    result = await session.execute(
        select(TargetChannel).where(
            TargetChannel.is_active.is_(True),
            TargetChannel.validation_status == TargetValidationStatus.valid,
        )
    )
    return list(result.scalars().all())


async def handle_auth_request(payload: dict) -> None:
    account_id = UUID(payload["account_id"])
    gateway = TelegramGateway()
    async with SessionLocal() as session:
        account = await get_account(session, account_id)
        profile = await _get_profile(session, account_id)
        if profile is None:
            await mark_auth_failed(session, account_id, "Client profile is missing")
            return
        proxy = await _resolve_proxy(session, account_id)
        account_session = await get_account_session(session, account_id)

        try:
            if payload["step"] == "start":
                result = await gateway.send_login_code(
                    account=account,
                    profile=profile,
                    proxy=proxy,
                    session_blob=account_session.session_blob,
                )
                await record_auth_code_requested(
                    session,
                    account_id=account_id,
                    phone_code_hash=result.phone_code_hash,
                    session_string=result.session_string,
                    dc_id=result.dc_id,
                    server_address=result.server_address,
                    port=result.port,
                    expires_in_seconds=result.expires_in_seconds,
                )
            else:
                result = await gateway.complete_login(
                    account=account,
                    profile=profile,
                    proxy=proxy,
                    session_blob=account_session.session_blob,
                    phone_code_hash=account_session.phone_code_hash,
                    code=payload.get("code"),
                    password=payload.get("password"),
                )
                if result.requires_password:
                    await mark_auth_password_required(session, account_id, result.error)
                    return
                if not result.authorized or not result.session_string:
                    await mark_auth_failed(
                        session, account_id, result.error or "Authorization failed"
                    )
                    return
                await complete_account_authorization(
                    session,
                    account_id=account_id,
                    session_string=result.session_string,
                    dc_id=result.dc_id,
                    server_address=result.server_address,
                    port=result.port,
                )
        except Exception as exc:  # noqa: BLE001
            await mark_auth_failed(session, account_id, str(exc))
            await log_event(
                session,
                event_type=SystemEventType.system_error,
                message=f"Auth flow failed for {account.label}",
                entity_type="account",
                entity_id=str(account.id),
                payload={"error": str(exc)},
            )


async def handle_publish_job(payload: dict) -> None:
    job_id = UUID(payload["job_id"])
    gateway = TelegramGateway()
    settings = get_settings()
    async with SessionLocal() as session:
        await release_expired_cooldowns(session)
        result = await session.execute(
            select(PublishJob).where(PublishJob.id == job_id)
        )
        job = result.scalar_one_or_none()
        if job is None:
            return

        delay = (_as_aware(job.not_before) - utcnow()).total_seconds()
        if delay > 0:
            await asyncio.sleep(delay)

        job = await mark_publish_job_locked(session, job.id, WORKER_ID)
        if job is None:
            return

        draft_result = await session.execute(
            select(CommentDraft).where(CommentDraft.id == job.draft_id)
        )
        draft = draft_result.scalar_one()
        account = await get_account(session, job.account_id)
        if account_in_sleep_window(account):
            job.status = PublishJobStatus.queued
            job.not_before = utcnow() + timedelta(minutes=5)
            job.locked_at = None
            job.worker_id = None
            job.last_error = "Rescheduled: sleep window"
            await session.commit()
            await queue.enqueue(QueueTopics.publish_jobs, {"job_id": str(job.id)})
            return

        if account.status == AccountStatus.cooldown:
            job.status = PublishJobStatus.blocked
            job.last_error = "Account is in cooldown"
            job.locked_at = None
            job.worker_id = None
            await session.commit()
            return

        if account.spam_restricted_until and _as_aware(
            account.spam_restricted_until
        ) > utcnow():
            job.status = PublishJobStatus.blocked
            job.last_error = (
                f"Account is spam-restricted until "
                f"{account.spam_restricted_until.isoformat()}"
            )
            job.locked_at = None
            job.worker_id = None
            await session.commit()
            return

        profile = await _get_profile(session, account.id)
        if profile is None or profile.locked_at is None:
            await mark_publish_job_failed(
                session,
                job.id,
                "Missing or unlocked client profile",
                blocked_config=True,
            )
            return
        account_session = await get_account_session(session, account.id)
        if (
            account_session.auth_step != AuthStep.authorized
            or not account_session.session_blob
        ):
            await mark_publish_job_failed(
                session, job.id, "Authorized session is missing", blocked_config=True
            )
            return
        proxy = await _resolve_proxy(session, account.id)
        discussion_entity = draft.generation_meta.get("discussion_entity")
        if not discussion_entity:
            await mark_publish_job_failed(
                session, job.id, "Discussion target is missing", blocked_config=True
            )
            return
        comment_to_raw = draft.generation_meta.get("comment_to")
        comment_to = int(comment_to_raw) if comment_to_raw is not None else None
        reply_to_raw = draft.generation_meta.get("reply_to")
        reply_to = int(reply_to_raw) if reply_to_raw is not None else None

        comment_limit = effective_limit(account, "comments", settings)
        comment_check = await check_quota(account.id, "comments", comment_limit)
        if not comment_check.allowed:
            job.status = PublishJobStatus.blocked
            job.last_error = (
                f"Daily comment quota exceeded: "
                f"{comment_check.current}/{comment_check.limit}"
            )
            job.locked_at = None
            job.worker_id = None
            await log_event(
                session,
                event_type=SystemEventType.system_error,
                level=EventLevel.warning,
                message="Daily comment quota exceeded",
                entity_type="account",
                entity_id=str(account.id),
                payload={
                    "current": comment_check.current,
                    "limit": comment_check.limit,
                },
            )
            await session.commit()
            return

        try:
            job.status = PublishJobStatus.sending
            await session.commit()
            publish_result = await gateway.publish_comment(
                account=account,
                profile=profile,
                session_blob=account_session.session_blob,
                proxy=proxy,
                discussion_entity=discussion_entity,
                message=draft.content or "",
                comment_to=comment_to,
                reply_to=reply_to,
            )
        except (FloodWaitError, AccountCooldownError) as exc:
            wait_seconds = (
                int(getattr(exc, "seconds", 0))
                if isinstance(exc, FloodWaitError)
                else 0
            )
            if isinstance(exc, FloodWaitError):
                multiplier = await bump_flood_streak(account.id, "comment")
                effective_wait = wait_seconds * multiplier
                await create_cooldown(
                    session,
                    account_id=account.id,
                    scope=CooldownScope.comment,
                    wait_seconds=effective_wait,
                    source_error=f"{exc} (streak x{multiplier})",
                )
                wait_seconds = effective_wait
                reloaded = await session.get(PublishJob, job_id)
                if reloaded and await try_reassign_publish_after_flood(
                    session,
                    reloaded,
                    wait_seconds,
                    settings.flood_reassign_threshold_seconds,
                ):
                    await queue.enqueue(
                        QueueTopics.publish_jobs, {"job_id": str(job_id)}
                    )
                    return
            j2 = await session.get(PublishJob, job_id)
            if j2:
                j2.status = PublishJobStatus.blocked
                j2.last_error = f"Cooldown: {exc}"
                j2.locked_at = None
                j2.worker_id = None
                await session.commit()
        except Exception as exc:  # noqa: BLE001
            async with SessionLocal() as s_err:
                if is_fatal_session_error(exc):
                    await mark_account_revoked(
                        s_err, account.id, f"Fatal session error: {exc!s}"
                    )
                else:
                    await mark_publish_job_failed(s_err, job_id, str(exc))
                    acc2 = await s_err.get(Account, account.id)
                    if acc2:
                        acc2.status = AccountStatus.error
                await log_event(
                    s_err,
                    event_type=SystemEventType.system_error,
                    message=f"Publish job {job_id} failed",
                    entity_type="publish_job",
                    entity_id=str(job_id),
                    payload={"error": str(exc)},
                )
                await s_err.commit()
        else:
            async with SessionLocal() as s_ok:
                jok = await s_ok.get(PublishJob, job_id)
                aok = await s_ok.get(Account, account.id)
                if jok and aok:
                    jok.status = PublishJobStatus.sent
                    jok.telegram_message_id = publish_result.telegram_message_id
                    jok.last_error = None
                    jok.locked_at = None
                    jok.worker_id = None
                    aok.last_seen_at = utcnow()
                    await incr_quota(account.id, "comments")
                    await reset_flood_streak(account.id, "comment")
                    await log_event(
                        s_ok,
                        event_type=SystemEventType.publish_sent,
                        message=f"Publish job {jok.id} sent",
                        entity_type="publish_job",
                        entity_id=str(jok.id),
                    )
                    await s_ok.commit()


class TelegramClientManager:
    def __init__(self) -> None:
        self.gateway = TelegramGateway()
        self.comment_scenario = CommentScenario()
        self.join_scenario = JoinScenario()
        self._listener_signatures: dict[UUID, tuple[str, ...]] = {}

    async def _stop_listener(self, account_id: UUID) -> None:
        await self.comment_scenario.stop_for_account(account_id)
        self._listener_signatures.pop(account_id, None)
        async with SessionLocal() as session:
            await mark_listener_state(session, account_id, running=False)

    async def reconcile(self) -> None:
        async with SessionLocal() as session:
            targets = await _get_active_targets(session)
            target_signature = tuple(sorted(str(target.id) for target in targets))
            accounts_result = await session.execute(
                select(Account)
                .where(Account.status == AccountStatus.connected)
                .order_by(Account.created_at.asc())
            )
            accounts = list(accounts_result.scalars().all())
            active_account_ids = {account.id for account in accounts}

            stale_listeners = [
                account_id
                for account_id in self._listener_signatures
                if account_id not in active_account_ids
            ]
            for account_id in stale_listeners:
                await self._stop_listener(account_id)

            for account in accounts:
                profile = await _get_profile(session, account.id)
                if profile is None or profile.locked_at is None:
                    continue
                account_session = await get_account_session(session, account.id)
                if (
                    account_session.auth_step != AuthStep.authorized
                    or not account_session.session_blob
                ):
                    continue
                existing_signature = self._listener_signatures.get(account.id)
                client = self.comment_scenario._listeners.get(account.id)
                if (
                    existing_signature == target_signature
                    and client is not None
                    and client.is_connected()
                ):
                    continue
                if client is not None:
                    await self._stop_listener(account.id)
                if not targets:
                    continue
                try:
                    await self.comment_scenario.start_for_account(account.id, targets)
                    self._listener_signatures[account.id] = target_signature
                except Exception as exc:  # noqa: BLE001
                    account.status = AccountStatus.error
                    account_session.listener_running = False
                    account_session.last_error = str(exc)
                    await log_event(
                        session,
                        event_type=SystemEventType.system_error,
                        message=f"Failed to start listener for {account.label}",
                        entity_type="account",
                        entity_id=str(account.id),
                        payload={"error": str(exc)},
                    )
                    await session.commit()

    async def reconcile_loop(self) -> None:
        while True:
            await self.reconcile()
            await asyncio.sleep(15)


async def handle_join_job(payload: dict) -> None:
    account_id = UUID(payload["account_id"])
    target = payload.get("target")
    join_type = payload.get("join_type", "public")
    if not target:
        logger.warning("Join job missing target for account %s", account_id)
        return

    async with SessionLocal() as session:
        settings = get_settings()
        account_obj = await session.get(Account, account_id)
        join_limit = (
            effective_limit(account_obj, "joins", settings)
            if account_obj
            else settings.daily_join_limit
        )
        join_check = await check_quota(account_id, "joins", join_limit)
        if not join_check.allowed:
            logger.warning(
                "Join job skipped for account %s: daily quota %s/%s",
                account_id,
                join_check.current,
                join_check.limit,
            )
            await log_event(
                session,
                event_type=SystemEventType.system_error,
                level=EventLevel.warning,
                message="Daily join quota exceeded",
                entity_type="account",
                entity_id=str(account_id),
                payload={"current": join_check.current, "limit": join_check.limit},
            )
            await session.commit()
            return
        account = await get_account(session, account_id)
        if account.status == AccountStatus.cooldown:
            logger.warning(
                "Join job skipped for account %s: cooldown active", account_id
            )
            return
        profile = await _get_profile(session, account_id)
        if profile is None or profile.locked_at is None:
            logger.warning(
                "Join job skipped for account %s: profile missing or unlocked",
                account_id,
            )
            return
        account_session = await get_account_session(session, account_id)
        if (
            account_session.auth_step != AuthStep.authorized
            or not account_session.session_blob
        ):
            logger.warning(
                "Join job skipped for account %s: not authorized", account_id
            )
            return
        proxy = await _resolve_proxy(session, account_id)

    manager = JoinScenario()
    try:
        if join_type == "public":
            await manager.join_public(
                account=account,
                profile=profile,
                account_session=account_session,
                proxy=proxy,
                username=target,
            )
        else:
            await manager.join_private(
                account=account,
                profile=profile,
                account_session=account_session,
                proxy=proxy,
                invite_link=target,
            )
        await incr_quota(account_id, "joins")
    except AccountCooldownError as exc:
        logger.warning(
            "Join job blocked by cooldown for account %s: %s", account_id, exc
        )
    except Exception as exc:  # noqa: BLE001
        logger.exception("Join job failed for account %s", account_id)
        async with SessionLocal() as session:
            await log_event(
                session,
                event_type=SystemEventType.system_error,
                message=f"Join job failed for {account.label}",
                entity_type="account",
                entity_id=str(account_id),
                payload={"error": str(exc), "target": target, "join_type": join_type},
            )
            await session.commit()


async def account_health_loop() -> None:
    while True:
        settings = get_settings()
        await asyncio.sleep(max(60, settings.account_health_interval_seconds))
        gateway = TelegramGateway()
        async with SessionLocal() as session:
            res = await session.execute(
                select(Account).where(Account.status == AccountStatus.connected)
            )
            account_ids = [a.id for a in res.scalars().all()]
        for aid in account_ids:
            try:
                async with SessionLocal() as session:
                    acc = await session.get(Account, aid)
                    if not acc or acc.status != AccountStatus.connected:
                        continue
                    profile = await _get_profile(session, aid)
                    if not profile or not profile.locked_at:
                        continue
                    a_sess = await get_account_session(session, aid)
                    if not a_sess.session_blob:
                        continue
                    proxy = await _resolve_proxy(session, aid)
                    acct = acc
                    prof = profile
                    sb = a_sess.session_blob
                    pr = proxy
                ping = await gateway.ping_account(
                    account=acct,
                    profile=prof,
                    session_blob=sb,
                    proxy=pr,
                )
                async with SessionLocal() as s2:
                    a2 = await s2.get(Account, aid)
                    if a2:
                        a2.health_checked_at = utcnow()
                        a2.last_seen_at = utcnow()
                        if ping.user_id is not None:
                            a2.telegram_user_id = ping.user_id
                        a2.is_premium = ping.is_premium
                    await log_event(
                        s2,
                        event_type=SystemEventType.account_health_check,
                        message="Periodic health check OK",
                        entity_type="account",
                        entity_id=str(aid),
                    )
                    await s2.commit()
            except Exception as e:  # noqa: BLE001
                logger.warning("Health check failed for %s: %s", aid, e)
                if is_fatal_session_error(e):
                    async with SessionLocal() as s3:
                        await mark_account_revoked(s3, aid, str(e))


async def main() -> None:
    async with SessionLocal() as session:
        await release_expired_cooldowns(session)
        await reconcile_stale_publish_jobs(session)

    manager = TelegramClientManager()
    reconcile_task = asyncio.create_task(manager.reconcile_loop())
    health_task = asyncio.create_task(account_health_loop())
    try:
        while True:
            auth_payload = await dequeue(QueueTopics.auth_requests, timeout_seconds=1)
            if auth_payload is not None:
                await handle_auth_request(auth_payload)
            publish_payload = await dequeue(QueueTopics.publish_jobs, timeout_seconds=1)
            if publish_payload is not None:
                await handle_publish_job(publish_payload)
            join_payload = await dequeue(QueueTopics.join_jobs, timeout_seconds=1)
            if join_payload is not None:
                await handle_join_job(join_payload)
            await asyncio.sleep(0.2)
    finally:
        reconcile_task.cancel()
        health_task.cancel()
        await manager.comment_scenario.sticky_manager.disconnect_all()


def run() -> None:
    asyncio.run(main())


if __name__ == "__main__":
    run()
