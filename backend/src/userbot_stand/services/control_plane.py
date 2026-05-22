from __future__ import annotations

from datetime import timedelta
from typing import Any
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import Select, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from userbot_stand.db.models import (
    Account,
    AccountEnvironment,
    AccountJoinLog,
    AccountProxyBinding,
    AccountSession,
    AccountStatus,
    ApprovalStatus,
    ApprovalTask,
    AuthStep,
    ClientProfile,
    CommentDraft,
    CooldownScope,
    DetectedPost,
    DiscussionTarget,
    DraftStatus,
    EventLevel,
    FloodCooldown,
    OutboundProxy,
    ProxyType,
    PublishJob,
    PublishJobStatus,
    Scenario,
    SystemEvent,
    SystemEventType,
    TargetChannel,
    TargetType,
    TargetValidationStatus,
    utcnow,
)
from userbot_stand.schemas.entities import (
    AccountCreate,
    AccountStatusAction,
    ClientProfileCreate,
    CommentDraftUpdate,
    DetectedPostCreate,
    OutboundProxyCreate,
    ScenarioCreate,
    ScenarioUpdate,
    TargetChannelCreate,
    TargetChannelUpdate,
)
from userbot_stand.services.security import encrypt_bytes


def _masked_phone(phone: str) -> str:
    if len(phone) <= 4:
        return phone
    return f"{phone[:2]}***{phone[-2:]}"


async def get_one_or_404(session: AsyncSession, stmt: Select[Any], message: str) -> Any:
    result = await session.execute(stmt)
    entity = result.scalar_one_or_none()
    if entity is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=message)
    return entity


async def log_event(
    session: AsyncSession,
    *,
    event_type: SystemEventType,
    message: str,
    level: EventLevel = EventLevel.info,
    entity_type: str | None = None,
    entity_id: str | None = None,
    payload: dict[str, Any] | None = None,
) -> SystemEvent:
    event = SystemEvent(
        event_type=event_type,
        message=message,
        level=level,
        entity_type=entity_type,
        entity_id=entity_id,
        payload=payload or {},
    )
    session.add(event)
    await session.flush()
    try:
        from userbot_stand.services import queue as queue_service

        await queue_service.publish_event(
            {
                "event_type": event_type.value,
                "level": level.value,
                "message": message,
                "entity_type": entity_type,
                "entity_id": entity_id,
                "created_at": event.created_at.isoformat() if event.created_at else None,
            }
        )
    except Exception:
        pass
    try:
        from userbot_stand.api.metrics import events_total

        if events_total is not None:
            events_total.labels(event_type=event_type.value, level=level.value).inc()
    except Exception:
        pass
    try:
        from userbot_stand.services.alerts import maybe_alert

        await maybe_alert(
            event_type=event_type.value,
            level=level.value,
            message=message,
            entity_type=entity_type,
            entity_id=entity_id,
            payload=payload,
        )
    except Exception:
        pass
    return event


async def create_account(session: AsyncSession, payload: AccountCreate) -> Account:
    account = Account(
        label=payload.label,
        phone_number=payload.phone_number,
        environment=payload.environment,
        status=AccountStatus.new,
        is_canary=payload.is_canary,
        telegram_api_id=payload.telegram_api_id,
        telegram_api_hash_enc=(
            encrypt_bytes(payload.telegram_api_hash.encode("utf-8"))
            if payload.telegram_api_hash
            else None
        ),
    )
    session.add(account)
    session.add(AccountSession(account=account))
    await session.flush()
    await log_event(
        session,
        event_type=SystemEventType.account_status_changed,
        message=f"Account {account.label} created",
        entity_type="account",
        entity_id=str(account.id),
    )
    await session.commit()
    await session.refresh(account)
    return account


async def list_accounts(session: AsyncSession) -> list[Account]:
    result = await session.execute(select(Account).order_by(Account.created_at.desc()))
    return list(result.scalars().all())


async def get_account(session: AsyncSession, account_id: UUID) -> Account:
    return await get_one_or_404(
        session, select(Account).where(Account.id == account_id), "Account not found"
    )


async def get_account_session(
    session: AsyncSession, account_id: UUID
) -> AccountSession:
    return await get_one_or_404(
        session,
        select(AccountSession).where(AccountSession.account_id == account_id),
        "Account session not found",
    )


async def get_client_profile(
    session: AsyncSession, account_id: UUID
) -> ClientProfile | None:
    result = await session.execute(
        select(ClientProfile).where(ClientProfile.account_id == account_id)
    )
    return result.scalar_one_or_none()


async def list_client_profiles(session: AsyncSession) -> list[ClientProfile]:
    result = await session.execute(
        select(ClientProfile).order_by(ClientProfile.created_at.desc())
    )
    return list(result.scalars().all())


async def get_bound_proxy(
    session: AsyncSession, account_id: UUID
) -> OutboundProxy | None:
    binding_result = await session.execute(
        select(AccountProxyBinding).where(AccountProxyBinding.account_id == account_id)
    )
    binding = binding_result.scalar_one_or_none()
    if binding is None:
        return None
    proxy_result = await session.execute(
        select(OutboundProxy).where(OutboundProxy.id == binding.proxy_id)
    )
    return proxy_result.scalar_one_or_none()


async def list_account_sessions(session: AsyncSession) -> list[AccountSession]:
    result = await session.execute(
        select(AccountSession).order_by(AccountSession.updated_at.desc())
    )
    return list(result.scalars().all())


async def apply_account_action(
    session: AsyncSession, account_id: UUID, payload: AccountStatusAction
) -> Account:
    account = await get_account(session, account_id)
    mapping = {
        "pause": AccountStatus.paused,
        "resume": AccountStatus.connected,
        "mark_error": AccountStatus.error,
        "reconnect": AccountStatus.connected,
        "relogin": AccountStatus.auth_pending,
    }
    account.status = mapping[payload.action]
    account.updated_at = utcnow()
    await log_event(
        session,
        event_type=SystemEventType.account_status_changed,
        message=f"Account {account.label} action applied: {payload.action}",
        entity_type="account",
        entity_id=str(account.id),
        payload={"action": payload.action},
    )
    await session.commit()
    await session.refresh(account)
    return account


async def upsert_client_profile(
    session: AsyncSession, account_id: UUID, payload: ClientProfileCreate
) -> ClientProfile:
    await get_account(session, account_id)
    profile_result = await session.execute(
        select(ClientProfile).where(ClientProfile.account_id == account_id)
    )
    profile = profile_result.scalar_one_or_none()
    if profile and profile.locked_at:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Client profile is locked"
        )
    if profile is None:
        profile = ClientProfile(account_id=account_id)
        session.add(profile)
    profile.app_version = payload.app_version
    profile.system_version = payload.system_version
    profile.device_label = payload.device_label
    profile.lang_code = payload.lang_code
    profile.system_lang_code = payload.system_lang_code or payload.lang_code
    profile.lang_pack = payload.lang_pack
    await session.commit()
    await session.refresh(profile)
    return profile


async def lock_client_profile(session: AsyncSession, account_id: UUID) -> ClientProfile:
    profile = await get_one_or_404(
        session,
        select(ClientProfile).where(ClientProfile.account_id == account_id),
        "Client profile not found",
    )
    if profile.locked_at is None:
        profile.locked_at = utcnow()
        await session.commit()
        await session.refresh(profile)
    return profile


async def create_proxy(
    session: AsyncSession, payload: OutboundProxyCreate
) -> OutboundProxy:
    proxy = OutboundProxy(**payload.model_dump())
    session.add(proxy)
    await session.commit()
    await session.refresh(proxy)
    return proxy


async def list_proxies(session: AsyncSession) -> list[OutboundProxy]:
    result = await session.execute(
        select(OutboundProxy).order_by(OutboundProxy.created_at.desc())
    )
    return list(result.scalars().all())


async def bind_proxy(
    session: AsyncSession, account_id: UUID, proxy_id: UUID
) -> AccountProxyBinding:
    account = await get_account(session, account_id)
    proxy = await get_one_or_404(
        session,
        select(OutboundProxy).where(OutboundProxy.id == proxy_id),
        "Proxy not found",
    )
    if account.environment == AccountEnvironment.prod and not proxy.enabled:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot bind disabled proxy to production account",
        )

    try:
        from userbot_stand.services.geo import validate_proxy_for_phone

        geo = await validate_proxy_for_phone(account.phone_number, proxy.host)
        if not geo.matches and geo.reason == "country-mismatch":
            await log_event(
                session,
                event_type=SystemEventType.system_error,
                level=EventLevel.warning,
                message=(
                    f"Proxy country {geo.proxy_country} does not match phone "
                    f"country {geo.phone_country} for account {account.label}"
                ),
                entity_type="account",
                entity_id=str(account_id),
                payload={
                    "phone_country": geo.phone_country,
                    "proxy_country": geo.proxy_country,
                    "proxy_id": str(proxy_id),
                },
            )
    except Exception:
        pass

    binding_result = await session.execute(
        select(AccountProxyBinding).where(AccountProxyBinding.account_id == account_id)
    )
    binding = binding_result.scalar_one_or_none()
    if binding is None:
        binding = AccountProxyBinding(account_id=account_id, proxy_id=proxy_id)
        session.add(binding)
    else:
        binding.proxy_id = proxy_id
    await session.commit()
    await session.refresh(binding)
    return binding


async def unbind_proxy(session: AsyncSession, account_id: UUID) -> None:
    await get_account(session, account_id)
    binding_result = await session.execute(
        select(AccountProxyBinding).where(AccountProxyBinding.account_id == account_id)
    )
    binding = binding_result.scalar_one_or_none()
    if binding:
        await session.delete(binding)
        await session.commit()


async def create_target_channel(
    session: AsyncSession, payload: TargetChannelCreate
) -> TargetChannel:
    channel = TargetChannel(
        title=payload.title,
        telegram_channel_id=payload.telegram_channel_id,
        username=payload.username,
    )
    session.add(channel)
    await session.flush()
    if payload.discussion_chat_id:
        session.add(
            DiscussionTarget(
                channel_id=channel.id,
                telegram_chat_id=payload.discussion_chat_id,
                title=payload.discussion_title,
            )
        )
        channel.validation_status = TargetValidationStatus.valid
        channel.validated_at = utcnow()
        channel.last_validation_error = None
    await session.commit()
    await session.refresh(channel)
    return channel


async def list_target_channels(session: AsyncSession) -> list[TargetChannel]:
    result = await session.execute(
        select(TargetChannel).order_by(TargetChannel.created_at.desc())
    )
    return list(result.scalars().all())


async def patch_target_channel(
    session: AsyncSession, target_id: UUID, payload: TargetChannelUpdate
) -> TargetChannel:
    channel = await get_one_or_404(
        session,
        select(TargetChannel).where(TargetChannel.id == target_id),
        "Target channel not found",
    )
    if payload.target_type is not None:
        channel.target_type = payload.target_type
    await session.commit()
    await session.refresh(channel)
    return channel


async def validate_target_channel(
    session: AsyncSession,
    *,
    channel_id: UUID,
    discussion_chat_id: str,
    discussion_title: str | None,
) -> TargetChannel:
    channel = await get_one_or_404(
        session,
        select(TargetChannel).where(TargetChannel.id == channel_id),
        "Target channel not found",
    )
    discussion = await session.get(DiscussionTarget, channel.id)
    if discussion is None:
        discussion = DiscussionTarget(
            channel_id=channel.id,
            telegram_chat_id=discussion_chat_id,
            title=discussion_title,
        )
        session.add(discussion)
    else:
        discussion.telegram_chat_id = discussion_chat_id
        discussion.title = discussion_title
        discussion.linked_at = utcnow()
    channel.validation_status = TargetValidationStatus.valid
    channel.validated_at = utcnow()
    channel.last_validation_error = None
    await log_event(
        session,
        event_type=SystemEventType.target_validated,
        message=f"Target {channel.title} validated",
        entity_type="target_channel",
        entity_id=str(channel.id),
        payload={"discussion_chat_id": discussion_chat_id},
    )
    await session.commit()
    await session.refresh(channel)
    return channel


async def mark_target_invalid(
    session: AsyncSession, *, channel_id: UUID, error: str
) -> TargetChannel:
    channel = await get_one_or_404(
        session,
        select(TargetChannel).where(TargetChannel.id == channel_id),
        "Target channel not found",
    )
    channel.validation_status = TargetValidationStatus.invalid
    channel.validated_at = utcnow()
    channel.last_validation_error = error
    await session.commit()
    await session.refresh(channel)
    return channel


async def create_scenario(session: AsyncSession, payload: ScenarioCreate) -> Scenario:
    scenario = Scenario(
        name=payload.name,
        prompt_template=payload.prompt_template,
        reaction_count=payload.reaction_count,
        approval_required=payload.approval_required,
        publish_delay_seconds=payload.publish_delay_seconds,
        allow_reassignment_on_block=payload.allow_reassignment_on_block,
        channel_ids=[str(item) for item in payload.channel_ids],
        account_ids=[str(item) for item in payload.account_ids],
        account_tags=list(payload.account_tags or []),
    )
    session.add(scenario)
    await session.commit()
    await session.refresh(scenario)
    return scenario


async def update_scenario(
    session: AsyncSession, scenario_id: UUID, payload: ScenarioUpdate
) -> Scenario:
    scenario = await get_one_or_404(
        session,
        select(Scenario).where(Scenario.id == scenario_id),
        "Scenario not found",
    )
    scenario.name = payload.name
    scenario.prompt_template = payload.prompt_template
    scenario.reaction_count = payload.reaction_count
    scenario.approval_required = payload.approval_required
    scenario.publish_delay_seconds = payload.publish_delay_seconds
    scenario.allow_reassignment_on_block = payload.allow_reassignment_on_block
    scenario.is_active = payload.is_active
    scenario.channel_ids = [str(item) for item in payload.channel_ids]
    scenario.account_ids = [str(item) for item in payload.account_ids]
    scenario.account_tags = list(payload.account_tags or [])
    scenario.updated_at = utcnow()
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Scenario name already exists",
        ) from exc
    await session.refresh(scenario)
    return scenario


async def list_scenarios(session: AsyncSession) -> list[Scenario]:
    result = await session.execute(
        select(Scenario).order_by(Scenario.created_at.desc())
    )
    return list(result.scalars().all())


async def create_detected_post(
    session: AsyncSession, payload: DetectedPostCreate
) -> tuple[DetectedPost, bool]:
    """Insert or return existing row. ``True`` = newly persisted (caller may enqueue work)."""
    existing_result = await session.execute(
        select(DetectedPost).where(
            DetectedPost.channel_id == payload.channel_id,
            DetectedPost.telegram_post_id == payload.telegram_post_id,
        )
    )
    existing = existing_result.scalar_one_or_none()
    if existing is not None:
        return existing, False

    post = DetectedPost(**payload.model_dump())
    session.add(post)
    try:
        await session.flush()
    except IntegrityError:
        await session.rollback()
        dup = await get_one_or_404(
            session,
            select(DetectedPost).where(
                DetectedPost.channel_id == payload.channel_id,
                DetectedPost.telegram_post_id == payload.telegram_post_id,
            ),
            "Detected post not found after duplicate insert",
        )
        return dup, False
    await log_event(
        session,
        event_type=SystemEventType.post_detected,
        message=f"Detected post {post.telegram_post_id}",
        entity_type="post",
        entity_id=str(post.id),
        payload={"channel_id": str(post.channel_id)},
    )
    await session.commit()
    await session.refresh(post)
    return post, True


async def list_detected_posts(session: AsyncSession) -> list[DetectedPost]:
    result = await session.execute(
        select(DetectedPost).order_by(DetectedPost.created_at.desc())
    )
    return list(result.scalars().all())


async def create_draft(
    session: AsyncSession,
    *,
    scenario_id: UUID,
    post_id: UUID,
    account_id: UUID,
    content: str,
    generation_meta: dict[str, Any],
) -> CommentDraft:
    existing_result = await session.execute(
        select(CommentDraft).where(
            CommentDraft.scenario_id == scenario_id,
            CommentDraft.post_id == post_id,
            CommentDraft.account_id == account_id,
        )
    )
    existing = existing_result.scalar_one_or_none()
    if existing is not None:
        return existing

    draft = CommentDraft(
        scenario_id=scenario_id,
        post_id=post_id,
        account_id=account_id,
        content=content,
        status=DraftStatus.generated,
        generation_meta=generation_meta,
    )
    session.add(draft)
    try:
        await session.flush()
    except IntegrityError:
        await session.rollback()
        return await get_one_or_404(
            session,
            select(CommentDraft).where(
                CommentDraft.scenario_id == scenario_id,
                CommentDraft.post_id == post_id,
                CommentDraft.account_id == account_id,
            ),
            "Draft not found after duplicate insert",
        )
    session.add(ApprovalTask(draft_id=draft.id))
    await log_event(
        session,
        event_type=SystemEventType.draft_generated,
        message=f"Draft generated for account {account_id}",
        entity_type="draft",
        entity_id=str(draft.id),
    )
    await session.commit()
    await session.refresh(draft)
    return draft


async def list_drafts(session: AsyncSession) -> list[CommentDraft]:
    result = await session.execute(
        select(CommentDraft).order_by(CommentDraft.created_at.desc())
    )
    return list(result.scalars().all())


async def update_draft_content(
    session: AsyncSession, draft_id: UUID, payload: CommentDraftUpdate
) -> CommentDraft:
    draft = await get_one_or_404(
        session,
        select(CommentDraft).where(CommentDraft.id == draft_id),
        "Draft not found",
    )
    draft.content = payload.content
    draft.status = DraftStatus.edited
    await session.commit()
    await session.refresh(draft)
    return draft


async def list_approval_tasks(session: AsyncSession) -> list[ApprovalTask]:
    result = await session.execute(
        select(ApprovalTask).order_by(ApprovalTask.created_at.desc())
    )
    return list(result.scalars().all())


async def approve_draft(
    session: AsyncSession, draft_id: UUID, reviewer_note: str | None = None
) -> PublishJob:
    draft = await get_one_or_404(
        session,
        select(CommentDraft).where(CommentDraft.id == draft_id),
        "Draft not found",
    )
    approval = await get_one_or_404(
        session,
        select(ApprovalTask).where(ApprovalTask.draft_id == draft_id),
        "Approval task not found",
    )
    scenario = await get_one_or_404(
        session,
        select(Scenario).where(Scenario.id == draft.scenario_id),
        "Scenario not found",
    )
    existing_job_result = await session.execute(
        select(PublishJob).where(PublishJob.draft_id == draft.id)
    )
    existing_job = existing_job_result.scalar_one_or_none()
    if existing_job is not None:
        return existing_job
    draft.status = DraftStatus.approved
    approval.status = ApprovalStatus.approved
    approval.reviewer_note = reviewer_note
    approval.resolved_at = utcnow()
    job = PublishJob(
        draft_id=draft.id,
        account_id=draft.account_id,
        post_id=draft.post_id,
        status=PublishJobStatus.queued,
        not_before=utcnow() + timedelta(seconds=scenario.publish_delay_seconds),
        attempt_count=0,
    )
    session.add(job)
    await session.flush()
    await log_event(
        session,
        event_type=SystemEventType.publish_requested,
        message=f"Publish queued for draft {draft.id}",
        entity_type="publish_job",
        entity_id=str(job.id),
        payload={"draft_id": str(draft.id)},
    )
    await session.commit()
    await session.refresh(job)
    return job


async def reject_draft(
    session: AsyncSession, draft_id: UUID, reviewer_note: str | None = None
) -> ApprovalTask:
    draft = await get_one_or_404(
        session,
        select(CommentDraft).where(CommentDraft.id == draft_id),
        "Draft not found",
    )
    approval = await get_one_or_404(
        session,
        select(ApprovalTask).where(ApprovalTask.draft_id == draft_id),
        "Approval task not found",
    )
    draft.status = DraftStatus.rejected
    approval.status = ApprovalStatus.rejected
    approval.reviewer_note = reviewer_note
    approval.resolved_at = utcnow()
    await session.commit()
    await session.refresh(approval)
    return approval


async def list_publish_jobs(session: AsyncSession) -> list[PublishJob]:
    result = await session.execute(
        select(PublishJob).order_by(PublishJob.created_at.desc())
    )
    return list(result.scalars().all())


async def mark_publish_job_locked(
    session: AsyncSession, job_id: UUID, worker_id: str
) -> PublishJob | None:
    job = await get_one_or_404(
        session,
        select(PublishJob).where(PublishJob.id == job_id),
        "Publish job not found",
    )
    if job.status != PublishJobStatus.queued or job.locked_at is not None:
        return None
    job.locked_at = utcnow()
    job.worker_id = worker_id
    job.attempt_count += 1
    await session.commit()
    await session.refresh(job)
    return job


async def mark_publish_job_failed(
    session: AsyncSession, job_id: UUID, error: str, *, blocked_config: bool = False
) -> PublishJob:
    job = await get_one_or_404(
        session,
        select(PublishJob).where(PublishJob.id == job_id),
        "Publish job not found",
    )
    job.status = (
        PublishJobStatus.blocked_config if blocked_config else PublishJobStatus.failed
    )
    job.last_error = error
    job.locked_at = None
    await session.commit()
    await session.refresh(job)
    return job


async def list_cooldowns(session: AsyncSession) -> list[FloodCooldown]:
    result = await session.execute(
        select(FloodCooldown).order_by(FloodCooldown.created_at.desc())
    )
    return list(result.scalars().all())


async def create_cooldown(
    session: AsyncSession,
    *,
    account_id: UUID,
    scope: CooldownScope,
    wait_seconds: int,
    source_error: str,
) -> FloodCooldown:
    cooldown = FloodCooldown(
        account_id=account_id,
        scope=scope,
        wait_seconds=wait_seconds,
        cooldown_until=utcnow() + timedelta(seconds=wait_seconds),
        source_error=source_error,
    )
    account = await get_account(session, account_id)
    account.status = AccountStatus.cooldown
    session.add(cooldown)
    await log_event(
        session,
        event_type=SystemEventType.flood_wait,
        level=EventLevel.warning,
        message=f"Flood wait on account {account.label} for {wait_seconds}s",
        entity_type="account",
        entity_id=str(account_id),
        payload={"scope": scope.value, "wait_seconds": wait_seconds},
    )
    await session.commit()
    await session.refresh(cooldown)
    return cooldown


async def release_expired_cooldowns(session: AsyncSession) -> int:
    now = utcnow()
    result = await session.execute(
        select(FloodCooldown).where(FloodCooldown.cooldown_until <= now)
    )
    cooldowns = list(result.scalars().all())
    released = 0
    for cooldown in cooldowns:
        account = await get_account(session, cooldown.account_id)
        account.status = AccountStatus.connected
        await session.delete(cooldown)
        released += 1
    if released:
        await session.commit()
    return released


async def list_events(session: AsyncSession) -> list[SystemEvent]:
    result = await session.execute(
        select(SystemEvent).order_by(SystemEvent.created_at.desc())
    )
    return list(result.scalars().all())


async def record_auth_code_requested(
    session: AsyncSession,
    *,
    account_id: UUID,
    phone_code_hash: str,
    session_string: str,
    dc_id: int | None = None,
    server_address: str | None = None,
    port: int | None = None,
    expires_in_seconds: int | None = None,
) -> AccountSession:
    account = await get_account(session, account_id)
    db_session = await get_account_session(session, account_id)
    db_session.phone_code_hash = phone_code_hash
    db_session.session_blob = encrypt_bytes(session_string.encode("utf-8"))
    db_session.dc_id = dc_id
    db_session.server_address = server_address
    db_session.port = port
    db_session.auth_step = AuthStep.code_requested
    db_session.auth_requested_at = utcnow()
    db_session.auth_expires_at = utcnow() + timedelta(seconds=expires_in_seconds or 900)
    db_session.last_error = None
    account.status = AccountStatus.auth_pending
    await log_event(
        session,
        event_type=SystemEventType.auth_code_sent,
        message=f"Login code requested for {account.label}",
        entity_type="account",
        entity_id=str(account.id),
        payload={"masked_phone": _masked_phone(account.phone_number)},
    )
    await session.commit()
    await session.refresh(db_session)
    return db_session


async def mark_auth_password_required(
    session: AsyncSession, account_id: UUID, error: str | None = None
) -> AccountSession:
    account = await get_account(session, account_id)
    db_session = await get_account_session(session, account_id)
    db_session.auth_step = AuthStep.password_required
    db_session.last_error = error
    account.status = AccountStatus.auth_pending
    await log_event(
        session,
        event_type=SystemEventType.auth_password_required,
        message=f"Password required for {account.label}",
        entity_type="account",
        entity_id=str(account.id),
    )
    await session.commit()
    await session.refresh(db_session)
    return db_session


async def mark_auth_failed(
    session: AsyncSession, account_id: UUID, error: str
) -> AccountSession:
    account = await get_account(session, account_id)
    db_session = await get_account_session(session, account_id)
    db_session.auth_step = AuthStep.failed
    db_session.last_error = error
    account.status = AccountStatus.error
    await session.commit()
    await session.refresh(db_session)
    return db_session


async def complete_account_authorization(
    session: AsyncSession,
    *,
    account_id: UUID,
    session_string: str,
    dc_id: int | None = None,
    server_address: str | None = None,
    port: int | None = None,
) -> AccountSession:
    account = await get_account(session, account_id)
    db_session = await get_account_session(session, account_id)
    db_session.session_blob = encrypt_bytes(session_string.encode("utf-8"))
    db_session.dc_id = dc_id
    db_session.server_address = server_address
    db_session.port = port
    db_session.phone_code_hash = None
    db_session.auth_step = AuthStep.authorized
    db_session.auth_requested_at = None
    db_session.auth_expires_at = None
    db_session.last_error = None
    account.status = AccountStatus.connected
    account.last_seen_at = utcnow()
    await lock_client_profile(session, account_id)
    await log_event(
        session,
        event_type=SystemEventType.auth_completed,
        message=f"Account {account.label} authorized",
        entity_type="account",
        entity_id=str(account.id),
    )
    await session.commit()
    await session.refresh(db_session)
    return db_session


async def mark_listener_state(
    session: AsyncSession, account_id: UUID, *, running: bool
) -> AccountSession:
    db_session = await get_account_session(session, account_id)
    db_session.listener_running = running
    db_session.listener_started_at = utcnow() if running else None
    await log_event(
        session,
        event_type=SystemEventType.listener_started
        if running
        else SystemEventType.listener_stopped,
        message=f"Listener {'started' if running else 'stopped'} for account {account_id}",
        entity_type="account",
        entity_id=str(account_id),
    )
    await session.commit()
    await session.refresh(db_session)
    return db_session


async def reconcile_stale_publish_jobs(
    session: AsyncSession, stale_for_seconds: int = 300
) -> int:
    stale_before = utcnow() - timedelta(seconds=stale_for_seconds)
    result = await session.execute(
        select(PublishJob).where(
            PublishJob.status == PublishJobStatus.sending,
            PublishJob.locked_at.is_not(None),
            PublishJob.locked_at <= stale_before,
        )
    )
    jobs = list(result.scalars().all())
    for job in jobs:
        job.status = PublishJobStatus.queued
        job.locked_at = None
        job.worker_id = None
        job.last_error = "Recovered stale sending job after restart"
    if jobs:
        await session.commit()
    return len(jobs)


async def list_account_join_logs(
    session: AsyncSession, account_id: UUID
) -> list[AccountJoinLog]:
    result = await session.execute(
        select(AccountJoinLog)
        .where(AccountJoinLog.account_id == account_id)
        .order_by(AccountJoinLog.joined_at.desc())
    )
    return list(result.scalars().all())


async def count_account_joins_today(session: AsyncSession, account_id: UUID) -> int:
    import datetime

    today = datetime.datetime.now(datetime.timezone.utc).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    result = await session.execute(
        select(func.count())
        .select_from(AccountJoinLog)
        .where(
            AccountJoinLog.account_id == account_id,
            AccountJoinLog.joined_at >= today,
        )
    )
    return result.scalar() or 0


async def get_runtime_metrics(session: AsyncSession) -> dict[str, int]:
    connected_accounts = await session.scalar(
        select(func.count())
        .select_from(Account)
        .where(Account.status == AccountStatus.connected)
    )
    running_listeners = await session.scalar(
        select(func.count())
        .select_from(AccountSession)
        .where(AccountSession.listener_running.is_(True))
    )
    tracked_channels = await session.scalar(
        select(func.count())
        .select_from(TargetChannel)
        .where(TargetChannel.is_active.is_(True))
    )
    queued_publish_jobs = await session.scalar(
        select(func.count())
        .select_from(PublishJob)
        .where(PublishJob.status == PublishJobStatus.queued)
    )
    pending_approval_tasks = await session.scalar(
        select(func.count())
        .select_from(ApprovalTask)
        .where(ApprovalTask.status == ApprovalStatus.pending)
    )
    revoked = await session.scalar(
        select(func.count())
        .select_from(Account)
        .where(Account.status == AccountStatus.revoked)
    )
    in_cooldown = await session.scalar(
        select(func.count())
        .select_from(Account)
        .where(Account.status == AccountStatus.cooldown)
    )
    return {
        "connected_accounts": connected_accounts or 0,
        "running_listeners": running_listeners or 0,
        "tracked_channels": tracked_channels or 0,
        "queued_publish_jobs": queued_publish_jobs or 0,
        "pending_approval_tasks": pending_approval_tasks or 0,
        "revoked_accounts": revoked or 0,
        "accounts_in_cooldown": in_cooldown or 0,
    }


async def mark_account_revoked(
    session: AsyncSession, account_id: UUID, reason: str
) -> Account:
    account = await get_account(session, account_id)
    account.status = AccountStatus.revoked
    account.updated_at = utcnow()
    db_session = await get_account_session(session, account_id)
    db_session.last_error = reason
    await log_event(
        session,
        event_type=SystemEventType.account_revoked,
        level=EventLevel.error,
        message=f"Account {account.label} marked revoked: {reason}",
        entity_type="account",
        entity_id=str(account_id),
        payload={"reason": reason},
    )
    await session.commit()
    await session.refresh(account)
    return account


async def _pick_alternate_scenario_account(
    session: AsyncSession, scenario: Scenario, exclude: UUID, now
) -> Account | None:
    for raw in scenario.account_ids:
        aid = UUID(str(raw))
        if aid == exclude:
            continue
        acc = await session.get(Account, aid)
        if not acc or acc.status != AccountStatus.connected:
            continue
        c_cnt = await session.scalar(
            select(func.count())
            .select_from(FloodCooldown)
            .where(
                FloodCooldown.account_id == aid,
                FloodCooldown.scope == CooldownScope.comment,
                FloodCooldown.cooldown_until > now,
            )
        )
        if (c_cnt or 0) > 0:
            continue
        return acc
    return None


async def try_reassign_publish_after_flood(
    session: AsyncSession, job: PublishJob, wait_seconds: int, threshold_seconds: int
) -> bool:
    if wait_seconds < threshold_seconds:
        return False
    draft = await session.get(CommentDraft, job.draft_id)
    if draft is None:
        return False
    scenario = await session.get(Scenario, draft.scenario_id)
    if scenario is None or not scenario.allow_reassignment_on_block:
        return False
    now = utcnow()
    nxt = await _pick_alternate_scenario_account(
        session, scenario, job.account_id, now
    )
    if nxt is None:
        return False
    draft.account_id = nxt.id
    job.account_id = nxt.id
    job.status = PublishJobStatus.queued
    job.locked_at = None
    job.worker_id = None
    job.last_error = f"Reassigned after {wait_seconds}s flood wait"
    await log_event(
        session,
        event_type=SystemEventType.publish_reassigned,
        level=EventLevel.info,
        message="Publish job reassigned to another account after flood",
        entity_type="publish_job",
        entity_id=str(job.id),
        payload={"new_account_id": str(nxt.id), "flood_seconds": wait_seconds},
    )
    await session.commit()
    return True


async def update_account_tags(
    session: AsyncSession, account_id: UUID, tags: list[str]
) -> Account:
    account = await get_account(session, account_id)
    account.tags = list({t.strip() for t in tags if t.strip()})
    account.updated_at = utcnow()
    await session.commit()
    await session.refresh(account)
    return account


async def update_account_schedule(
    session: AsyncSession,
    account_id: UUID,
    *,
    activity_timezone: str | None = None,
    sleep_window_start: str | None = None,
    sleep_window_end: str | None = None,
) -> Account:
    account = await get_account(session, account_id)
    if activity_timezone is not None:
        account.activity_timezone = activity_timezone
    if sleep_window_start is not None:
        account.sleep_window_start = sleep_window_start or None
    if sleep_window_end is not None:
        account.sleep_window_end = sleep_window_end or None
    account.updated_at = utcnow()
    await session.commit()
    await session.refresh(account)
    return account


def normalize_discussion_input(
    raw: str,
) -> tuple[str, str | None, str | None]:
    """Parse user-entered group reference.

    Returns (telegram_id_or_username, username_or_none, invite_link_or_none).
    Accepted forms:
      -100123…           → numeric supergroup id
      123…               → numeric supergroup id (will be normalized to -100…)
      @name | name       → public username
      https://t.me/name  → public username
      https://t.me/+hash → invite link (private)
    """
    text = (raw or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="Empty group identifier")

    if "t.me/" in text or "telegram.me/" in text:
        tail = text.rsplit("/", 1)[-1]
        if tail.startswith("+") or tail.startswith("joinchat"):
            return text, None, text
        return tail.lstrip("@"), tail.lstrip("@"), None

    if text.startswith("@"):
        uname = text[1:]
        return uname, uname, None

    digits = text.lstrip("-")
    if digits.isdigit():
        if text.startswith("-100"):
            return text, None, None
        if text.startswith("-"):
            return text, None, None
        return f"-100{text}", None, None

    return text, text, None


async def quick_add_discussion_target(
    session: AsyncSession,
    *,
    group_id: str,
    title: str | None,
    invite_link: str | None,
    scenario_id: UUID | None,
    account_ids: list[UUID],
    plain_group: bool = False,
) -> tuple[TargetChannel, list[UUID], bool]:
    """Create a discussion-group target and return (target, joinable_account_ids, scenario_updated).

    Caller is responsible for enqueueing join_jobs for the returned account_ids.
    """
    normalized_id, username, link_from_input = normalize_discussion_input(group_id)
    final_invite = invite_link or link_from_input

    existing_result = await session.execute(
        select(TargetChannel).where(
            TargetChannel.telegram_channel_id == normalized_id
        )
    )
    existing = existing_result.scalar_one_or_none()
    scenario_updated = False

    new_type = TargetType.group_chat if plain_group else TargetType.discussion_group

    if existing is not None:
        target = existing
        if plain_group:
            target.target_type = TargetType.group_chat
        if title and not target.title:
            target.title = title
        if username and not target.username:
            target.username = username
        if final_invite and not target.invite_link:
            target.invite_link = final_invite
    else:
        target = TargetChannel(
            title=title or username or normalized_id,
            telegram_channel_id=normalized_id,
            username=username,
            target_type=new_type,
            invite_link=final_invite,
            is_active=True,
            validation_status=TargetValidationStatus.valid,
            validated_at=utcnow(),
        )
        session.add(target)
        await session.flush()

    discussion = await session.get(DiscussionTarget, target.id)
    if discussion is None:
        discussion = DiscussionTarget(
            channel_id=target.id,
            telegram_chat_id=normalized_id,
            title=title or username,
        )
        session.add(discussion)
    else:
        discussion.telegram_chat_id = normalized_id
        if title and not discussion.title:
            discussion.title = title

    eligible_accounts: list[UUID] = list(account_ids)
    if scenario_id is not None:
        scenario = await get_one_or_404(
            session,
            select(Scenario).where(Scenario.id == scenario_id),
            "Scenario not found",
        )
        target_id_str = str(target.id)
        if target_id_str not in scenario.channel_ids:
            scenario.channel_ids = list(scenario.channel_ids) + [target_id_str]
            scenario_updated = True
        if not eligible_accounts:
            eligible_accounts = [UUID(aid) for aid in scenario.account_ids]

    await log_event(
        session,
        event_type=SystemEventType.target_validated,
        message=f"Discussion-group target {target.title} added via quick-add",
        entity_type="target_channel",
        entity_id=str(target.id),
        payload={
            "telegram_chat_id": normalized_id,
            "target_type": target.target_type.value,
            "scenario_id": str(scenario_id) if scenario_id else None,
            "join_accounts": [str(a) for a in eligible_accounts],
        },
    )

    await session.commit()
    await session.refresh(target)
    return target, eligible_accounts, scenario_updated


async def bulk_create_proxies(
    session: AsyncSession, lines: list[str]
) -> list[OutboundProxy]:
    created: list[OutboundProxy] = []
    for line in lines:
        raw = line.strip()
        if not raw or raw.startswith("#"):
            continue
        parts = raw.split(":")
        if len(parts) < 2:
            continue
        host, port_s = parts[0], parts[1]
        try:
            port = int(port_s)
        except ValueError:
            continue
        username = parts[2] if len(parts) > 2 else None
        password = parts[3] if len(parts) > 3 else None
        p = await create_proxy(
            session,
            OutboundProxyCreate(
                type=ProxyType.socks5,
                host=host,
                port=port,
                username=username,
                password_ref=password,
                enabled=True,
                notes=f"import:{host}",
            ),
        )
        created.append(p)
    return created
