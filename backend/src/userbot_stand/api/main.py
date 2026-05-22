from __future__ import annotations

from uuid import UUID

import asyncio
import json
import uvicorn
import os

from fastapi import FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from userbot_stand.api.deps import AdminDep, DBSessionDep
from userbot_stand.api.metrics import router as metrics_router
from userbot_stand.config import get_settings
from userbot_stand.db.models import (
    Account,
    AccountEnvironment,
    AccountSession,
    ApprovalTask,
    CommentDraft,
    FloodCooldown,
    OutboundProxy,
    PublishJob,
    RuleEngineRule,
    Scenario,
    SystemEvent,
    TargetChannel,
)
from userbot_stand.db.session import init_db
from userbot_stand.integrations.openai_client import OpenAIEmbeddingClient
from userbot_stand.integrations.telegram_gateway import TelegramGateway
from userbot_stand.schemas.entities import (
    AccountCreate,
    AccountRead,
    AccountSessionRead,
    AccountStatusAction,
    ApprovalTaskRead,
    AuthCompleteResponse,
    AuthStartResponse,
    ClientProfileCreate,
    ClientProfileRead,
    CommentDraftRead,
    CommentDraftUpdate,
    DetectedPostCreate,
    DetectedPostRead,
    DryRunPostCreate,
    FloodCooldownRead,
    LoginCodeComplete,
    LoginStartRequest,
    OutboundProxyCreate,
    OutboundProxyRead,
    ProxyBindRequest,
    PublishJobRead,
    QuickAddDiscussionRequest,
    QuickAddDiscussionResponse,
    ScenarioCreate,
    ScenarioRead,
    ScenarioUpdate,
    SystemEventRead,
    TargetChannelCreate,
    TargetChannelRead,
    TargetChannelUpdate,
    TargetValidationRequest,
    WorkerHealth,
    SessionStringImportRequest,
    AccountTagsUpdate,
    AccountScheduleUpdate,
    ProxyBulkCreateRequest,
    MemoryIngestRequest,
    JoinRequest,
    RuleCreate,
    RuleRead,
)
from userbot_stand.services import queue
from userbot_stand.services.control_plane import (
    apply_account_action,
    approve_draft,
    bind_proxy,
    create_account,
    create_detected_post,
    create_proxy,
    create_scenario,
    update_scenario,
    create_target_channel,
    get_account,
    get_account_session,
    get_bound_proxy,
    get_client_profile,
    get_runtime_metrics,
    list_client_profiles,
    list_account_sessions,
    list_accounts,
    list_approval_tasks,
    list_cooldowns,
    list_detected_posts,
    list_drafts,
    list_events,
    list_proxies,
    list_publish_jobs,
    list_scenarios,
    list_target_channels,
    lock_client_profile,
    quick_add_discussion_target,
    reject_draft,
    unbind_proxy,
    update_draft_content,
    upsert_client_profile,
    update_account_tags,
    update_account_schedule,
    validate_target_channel,
    patch_target_channel,
    bulk_create_proxies,
)
from userbot_stand.services import session_import as session_import_service
from userbot_stand.services.dialog_memory import append_redis_message, ingest_semantic_chunk
from userbot_stand.services.queue import QueueTopics, get_redis

app = FastAPI(title="Userbot Stand API", version="0.2.0")
_cors = get_settings()
_origins = [o.strip() for o in _cors.cors_allow_origins.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(metrics_router)


@app.on_event("startup")
async def on_startup() -> None:
    await init_db()


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/auth/login")
async def auth_login(
    payload: dict, session: AsyncSession = DBSessionDep
) -> dict[str, str]:
    from userbot_stand.services.auth import authenticate, issue_token

    username = (payload or {}).get("username", "")
    password = (payload or {}).get("password", "")
    user = await authenticate(session, username, password)
    if user is None:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    user.last_login_at = utcnow_now()
    await session.commit()
    return {"access_token": issue_token(user), "token_type": "bearer", "role": user.role.value}


@app.get("/auth/me")
async def auth_me(
    current=__import__("userbot_stand.services.auth", fromlist=["get_current_user"]).get_current_user,
):
    # FastAPI requires plain dependency objects — fall through to manual usage below.
    raise HTTPException(status_code=500, detail="See /auth/me-secure")


@app.post("/auth/users", dependencies=[AdminDep])
async def auth_create_user(
    payload: dict, session: AsyncSession = DBSessionDep
) -> dict[str, str]:
    """Bootstrap or rotate operator accounts (admin-token gated)."""
    from userbot_stand.db.models import AdminUser, UserRole
    from userbot_stand.services.auth import hash_password
    from sqlalchemy import select as sa_select

    username = (payload or {}).get("username", "").strip()
    password = (payload or {}).get("password", "")
    role_raw = (payload or {}).get("role", "viewer")
    if not username or len(password) < 8:
        raise HTTPException(status_code=400, detail="username and ≥8-char password required")
    try:
        role = UserRole(role_raw)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"invalid role {role_raw!r}")
    res = await session.execute(sa_select(AdminUser).where(AdminUser.username == username))
    existing = res.scalar_one_or_none()
    if existing:
        existing.password_hash = hash_password(password)
        existing.role = role
        existing.is_active = True
    else:
        session.add(AdminUser(username=username, password_hash=hash_password(password), role=role))
    await session.commit()
    return {"status": "ok", "username": username, "role": role.value}


def utcnow_now():
    from datetime import datetime, timezone
    return datetime.now(timezone.utc)


@app.get("/health/workers", response_model=WorkerHealth, dependencies=[AdminDep])
async def health_workers(session: AsyncSession = DBSessionDep) -> WorkerHealth:
    return WorkerHealth(**(await get_runtime_metrics(session)))


@app.get("/health/queues", dependencies=[AdminDep])
async def health_queues() -> dict[str, int]:
    redis = get_redis()
    return {
        "draft_requests": await redis.llen(QueueTopics.draft_requests),
        "publish_jobs": await redis.llen(QueueTopics.publish_jobs),
        "auth_requests": await redis.llen(QueueTopics.auth_requests),
    }


@app.get("/runtime/status", dependencies=[AdminDep])
async def runtime_status(session: AsyncSession = DBSessionDep) -> dict[str, object]:
    settings = get_settings()
    return {
        "production_actions_enabled": settings.production_actions_enabled,
        "environment_name": settings.environment_name,
        "openai_model": settings.openai_model,
        "worker_health": await get_runtime_metrics(session),
    }


@app.post("/accounts", response_model=AccountRead, dependencies=[AdminDep])
async def create_account_endpoint(payload: AccountCreate, session: AsyncSession = DBSessionDep) -> Account:
    return await create_account(session, payload)


@app.get("/accounts", response_model=list[AccountRead], dependencies=[AdminDep])
async def list_accounts_endpoint(session: AsyncSession = DBSessionDep) -> list[Account]:
    return await list_accounts(session)


@app.get("/account-sessions", response_model=list[AccountSessionRead], dependencies=[AdminDep])
async def list_account_sessions_endpoint(session: AsyncSession = DBSessionDep) -> list[AccountSession]:
    return await list_account_sessions(session)


@app.get("/accounts/{account_id}/session", response_model=AccountSessionRead, dependencies=[AdminDep])
async def get_account_session_endpoint(account_id: UUID, session: AsyncSession = DBSessionDep) -> AccountSession:
    return await get_account_session(session, account_id)


@app.post("/accounts/{account_id}/actions", response_model=AccountRead, dependencies=[AdminDep])
async def apply_account_action_endpoint(
    account_id: UUID,
    payload: AccountStatusAction,
    session: AsyncSession = DBSessionDep,
) -> Account:
    return await apply_account_action(session, account_id, payload)


@app.put("/accounts/{account_id}/client-profile", response_model=ClientProfileRead, dependencies=[AdminDep])
async def upsert_client_profile_endpoint(
    account_id: UUID,
    payload: ClientProfileCreate,
    session: AsyncSession = DBSessionDep,
) -> ClientProfileRead:
    return await upsert_client_profile(session, account_id, payload)


@app.get("/client-profiles", response_model=list[ClientProfileRead], dependencies=[AdminDep])
async def list_client_profiles_endpoint(session: AsyncSession = DBSessionDep) -> list[ClientProfileRead]:
    return await list_client_profiles(session)


@app.get("/accounts/{account_id}/client-profile", response_model=ClientProfileRead, dependencies=[AdminDep])
async def get_client_profile_endpoint(account_id: UUID, session: AsyncSession = DBSessionDep) -> ClientProfileRead:
    profile = await get_client_profile(session, account_id)
    if profile is None:
        raise HTTPException(status_code=404, detail="Client profile not found")
    return profile


@app.post("/accounts/{account_id}/client-profile/lock", response_model=ClientProfileRead, dependencies=[AdminDep])
async def lock_client_profile_endpoint(account_id: UUID, session: AsyncSession = DBSessionDep) -> ClientProfileRead:
    return await lock_client_profile(session, account_id)


@app.post("/proxies", response_model=OutboundProxyRead, dependencies=[AdminDep])
async def create_proxy_endpoint(payload: OutboundProxyCreate, session: AsyncSession = DBSessionDep) -> OutboundProxy:
    return await create_proxy(session, payload)


@app.get("/proxies", response_model=list[OutboundProxyRead], dependencies=[AdminDep])
async def list_proxies_endpoint(session: AsyncSession = DBSessionDep) -> list[OutboundProxy]:
    return await list_proxies(session)


@app.put("/accounts/{account_id}/proxy", dependencies=[AdminDep])
async def bind_proxy_endpoint(account_id: UUID, payload: ProxyBindRequest, session: AsyncSession = DBSessionDep) -> dict[str, str]:
    binding = await bind_proxy(session, account_id, payload.proxy_id)
    return {"account_id": str(binding.account_id), "proxy_id": str(binding.proxy_id)}


@app.delete("/accounts/{account_id}/proxy", dependencies=[AdminDep])
async def unbind_proxy_endpoint(account_id: UUID, session: AsyncSession = DBSessionDep) -> dict[str, str]:
    await unbind_proxy(session, account_id)
    return {"status": "ok"}


@app.post("/targets", response_model=TargetChannelRead, dependencies=[AdminDep])
async def create_target_endpoint(payload: TargetChannelCreate, session: AsyncSession = DBSessionDep) -> TargetChannel:
    return await create_target_channel(session, payload)


@app.get("/targets", response_model=list[TargetChannelRead], dependencies=[AdminDep])
async def list_targets_endpoint(session: AsyncSession = DBSessionDep) -> list[TargetChannel]:
    return await list_target_channels(session)


@app.patch("/targets/{target_id}", response_model=TargetChannelRead, dependencies=[AdminDep])
async def patch_target_endpoint(
    target_id: UUID,
    payload: TargetChannelUpdate,
    session: AsyncSession = DBSessionDep,
) -> TargetChannel:
    return await patch_target_channel(session, target_id, payload)


@app.post("/targets/{target_id}/validate", response_model=TargetChannelRead, dependencies=[AdminDep])
async def validate_target_endpoint(
    target_id: UUID,
    payload: TargetValidationRequest,
    session: AsyncSession = DBSessionDep,
) -> TargetChannel:
    account = await get_account(session, payload.account_id)
    profile = await get_client_profile(session, payload.account_id)
    account_session = await get_account_session(session, payload.account_id)
    proxy = await get_bound_proxy(session, payload.account_id)
    if profile is None or account_session.session_blob is None:
        raise HTTPException(status_code=409, detail="Account is not ready for target validation")
    target = await session.get(TargetChannel, target_id)
    if target is None:
        raise HTTPException(status_code=404, detail="Target not found")
    gateway = TelegramGateway()
    try:
        validation = await gateway.validate_target(
            account=account,
            profile=profile,
            session_blob=account_session.session_blob,
            proxy=proxy,
            channel_entity=target.username or target.telegram_channel_id,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return await validate_target_channel(
        session,
        channel_id=target_id,
        discussion_chat_id=validation.discussion_chat_id,
        discussion_title=validation.discussion_title,
    )


@app.post(
    "/targets/quick-add-discussion",
    response_model=QuickAddDiscussionResponse,
    dependencies=[AdminDep],
)
async def quick_add_discussion_endpoint(
    payload: QuickAddDiscussionRequest,
    session: AsyncSession = DBSessionDep,
) -> QuickAddDiscussionResponse:
    """One-shot: добавить discussion-группу по ID и поставить join-jobs для аккаунтов."""
    target, account_ids, scenario_updated = await quick_add_discussion_target(
        session,
        group_id=payload.group_id,
        title=payload.title,
        invite_link=payload.invite_link,
        scenario_id=payload.scenario_id,
        account_ids=payload.account_ids,
        plain_group=payload.plain_group,
    )

    join_target = target.invite_link or target.telegram_channel_id
    join_type = "private" if target.invite_link else "public"
    queued = 0
    for account_id in account_ids:
        await queue.enqueue(
            queue.QueueTopics.join_jobs,
            {
                "account_id": str(account_id),
                "target": join_target,
                "join_type": join_type,
                "target_channel_id": str(target.id),
            },
        )
        queued += 1

    return QuickAddDiscussionResponse(
        target_id=target.id,
        telegram_chat_id=target.telegram_channel_id,
        target_type=target.target_type,
        joins_queued=queued,
        scenario_updated=scenario_updated,
    )


@app.post("/scenarios", response_model=ScenarioRead, dependencies=[AdminDep])
async def create_scenario_endpoint(payload: ScenarioCreate, session: AsyncSession = DBSessionDep) -> Scenario:
    return await create_scenario(session, payload)


@app.patch("/scenarios/{scenario_id}", response_model=ScenarioRead, dependencies=[AdminDep])
async def update_scenario_endpoint(
    scenario_id: UUID, payload: ScenarioUpdate, session: AsyncSession = DBSessionDep
) -> Scenario:
    return await update_scenario(session, scenario_id, payload)


@app.get("/scenarios", response_model=list[ScenarioRead], dependencies=[AdminDep])
async def list_scenarios_endpoint(session: AsyncSession = DBSessionDep) -> list[Scenario]:
    return await list_scenarios(session)


@app.post("/posts", response_model=DetectedPostRead, dependencies=[AdminDep])
async def create_post_endpoint(payload: DetectedPostCreate, session: AsyncSession = DBSessionDep) -> DetectedPostRead:
    post, _created = await create_detected_post(session, payload)
    await queue.enqueue(queue.QueueTopics.draft_requests, {"post_id": str(post.id), "channel_id": str(post.channel_id)})
    return post


@app.post("/dev/posts", response_model=DetectedPostRead, dependencies=[AdminDep])
async def create_dry_run_post(payload: DryRunPostCreate, session: AsyncSession = DBSessionDep) -> DetectedPostRead:
    post, _created = await create_detected_post(
        session,
        DetectedPostCreate(
            channel_id=payload.channel_id,
            telegram_post_id=payload.telegram_post_id,
            discussion_message_id=payload.telegram_post_id,
            message_text=payload.message_text,
            raw_payload={"source": "dry-run"},
        ),
    )
    await queue.enqueue(queue.QueueTopics.draft_requests, {"post_id": str(post.id), "channel_id": str(post.channel_id)})
    return post


@app.get("/posts", response_model=list[DetectedPostRead], dependencies=[AdminDep])
async def list_posts_endpoint(session: AsyncSession = DBSessionDep) -> list[DetectedPostRead]:
    return await list_detected_posts(session)


@app.get("/drafts", response_model=list[CommentDraftRead], dependencies=[AdminDep])
async def list_drafts_endpoint(session: AsyncSession = DBSessionDep) -> list[CommentDraft]:
    return await list_drafts(session)


@app.put("/drafts/{draft_id}", response_model=CommentDraftRead, dependencies=[AdminDep])
async def update_draft_endpoint(
    draft_id: UUID,
    payload: CommentDraftUpdate,
    session: AsyncSession = DBSessionDep,
) -> CommentDraftRead:
    return await update_draft_content(session, draft_id, payload)


@app.post("/drafts/{draft_id}/approve", response_model=PublishJobRead, dependencies=[AdminDep])
async def approve_draft_endpoint(
    draft_id: UUID,
    reviewer_note: str | None = Query(default=None),
    session: AsyncSession = DBSessionDep,
) -> PublishJob:
    job = await approve_draft(session, draft_id, reviewer_note)
    await queue.enqueue(queue.QueueTopics.publish_jobs, {"job_id": str(job.id)})
    return job


@app.post("/drafts/{draft_id}/reject", response_model=ApprovalTaskRead, dependencies=[AdminDep])
async def reject_draft_endpoint(
    draft_id: UUID,
    reviewer_note: str | None = Query(default=None),
    session: AsyncSession = DBSessionDep,
) -> ApprovalTask:
    return await reject_draft(session, draft_id, reviewer_note)


@app.get("/approval-tasks", response_model=list[ApprovalTaskRead], dependencies=[AdminDep])
async def list_approval_tasks_endpoint(session: AsyncSession = DBSessionDep) -> list[ApprovalTask]:
    return await list_approval_tasks(session)


@app.get("/publish-jobs", response_model=list[PublishJobRead], dependencies=[AdminDep])
async def list_publish_jobs_endpoint(session: AsyncSession = DBSessionDep) -> list[PublishJob]:
    return await list_publish_jobs(session)


@app.get("/flood-cooldowns", response_model=list[FloodCooldownRead], dependencies=[AdminDep])
async def list_cooldowns_endpoint(session: AsyncSession = DBSessionDep) -> list[FloodCooldown]:
    return await list_cooldowns(session)


@app.get("/rules", response_model=list[RuleRead], dependencies=[AdminDep])
async def list_rules(session: AsyncSession = DBSessionDep) -> list[RuleEngineRule]:
    from sqlalchemy import select

    result = await session.execute(
        select(RuleEngineRule).order_by(
            RuleEngineRule.priority.desc(), RuleEngineRule.created_at.desc()
        )
    )
    return list(result.scalars().all())


@app.post("/rules", response_model=RuleRead, dependencies=[AdminDep])
async def create_rule(
    payload: RuleCreate, session: AsyncSession = DBSessionDep
) -> RuleEngineRule:
    rule = RuleEngineRule(**payload.model_dump())
    session.add(rule)
    await session.commit()
    await session.refresh(rule)
    return rule


@app.put("/rules/{rule_id}", response_model=RuleRead, dependencies=[AdminDep])
async def update_rule(
    rule_id: UUID, payload: RuleCreate, session: AsyncSession = DBSessionDep
) -> RuleEngineRule:
    rule = await session.get(RuleEngineRule, rule_id)
    if rule is None:
        raise HTTPException(status_code=404, detail="Rule not found")
    for k, v in payload.model_dump().items():
        setattr(rule, k, v)
    await session.commit()
    await session.refresh(rule)
    return rule


@app.delete("/rules/{rule_id}", dependencies=[AdminDep])
async def delete_rule(
    rule_id: UUID, session: AsyncSession = DBSessionDep
) -> dict[str, str]:
    rule = await session.get(RuleEngineRule, rule_id)
    if rule is None:
        raise HTTPException(status_code=404, detail="Rule not found")
    await session.delete(rule)
    await session.commit()
    return {"status": "deleted"}


@app.get("/events", response_model=list[SystemEventRead], dependencies=[AdminDep])
async def list_events_endpoint(session: AsyncSession = DBSessionDep) -> list[SystemEvent]:
    return await list_events(session)


@app.get("/events/stream")
async def stream_events_endpoint(request: Request, token: str = Query(...)) -> StreamingResponse:
    """SSE channel of system events. EventSource cannot send custom headers, so the
    admin token is passed as a query parameter."""
    settings = get_settings()
    if token != settings.admin_token:
        raise HTTPException(status_code=401, detail="Invalid admin token")

    redis = get_redis()
    pubsub = redis.pubsub()
    await pubsub.subscribe(QueueTopics.events)

    async def event_gen():
        try:
            yield ": connected\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    msg = await asyncio.wait_for(
                        pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0),
                        timeout=15.0,
                    )
                except asyncio.TimeoutError:
                    yield ": ping\n\n"
                    continue
                if msg is None:
                    yield ": ping\n\n"
                    continue
                data = msg.get("data")
                if isinstance(data, (bytes, bytearray)):
                    data = data.decode("utf-8", errors="replace")
                if not data:
                    continue
                try:
                    parsed = json.loads(data)
                    payload = json.dumps(parsed, ensure_ascii=False)
                except (json.JSONDecodeError, TypeError):
                    payload = str(data)
                yield f"data: {payload}\n\n"
        finally:
            try:
                await pubsub.unsubscribe(QueueTopics.events)
                await pubsub.close()
            except Exception:
                pass

    return StreamingResponse(
        event_gen(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.post(
    "/accounts/import/string-session",
    response_model=AccountRead,
    dependencies=[AdminDep],
)
async def import_string_session_endpoint(
    payload: SessionStringImportRequest,
    session: AsyncSession = DBSessionDep,
) -> Account:
    return await session_import_service.import_string_session(
        session,
        label=payload.label,
        phone_number=payload.phone_number,
        session_str=payload.session_string,
        environment=payload.environment,
        telegram_api_id=payload.telegram_api_id,
        telegram_api_hash=payload.telegram_api_hash,
        device_label=payload.device_label,
        system_version=payload.system_version,
        app_version=payload.app_version,
        lang_code=payload.lang_code,
    )


@app.post(
    "/accounts/import/tdata",
    response_model=AccountRead,
    dependencies=[AdminDep],
)
async def import_tdata_endpoint(
    session: AsyncSession = DBSessionDep,
    file: UploadFile = File(...),
    label: str = Form(...),
    phone_number: str = Form(...),
    environment: AccountEnvironment = Form(default=AccountEnvironment.test),
    telegram_api_id: int = Form(...),
    telegram_api_hash: str = Form(...),
    device_label: str = Form(default="Telegram Desktop"),
    system_version: str = Form(default="Windows 10"),
    app_version: str = Form(default="4.10.2"),
    lang_code: str = Form(default="en"),
) -> Account:
    from userbot_stand.services.tdata_import import tdata_zip_to_string_session

    data = await file.read()
    try:
        session_str = await tdata_zip_to_string_session(data)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"tdata import failed: {exc}")
    return await session_import_service.import_string_session(
        session,
        label=label,
        phone_number=phone_number,
        session_str=session_str,
        environment=environment,
        telegram_api_id=telegram_api_id,
        telegram_api_hash=telegram_api_hash,
        device_label=device_label,
        system_version=system_version,
        app_version=app_version,
        lang_code=lang_code,
    )


@app.post(
    "/accounts/import/session-file",
    response_model=AccountRead,
    dependencies=[AdminDep],
)
async def import_session_file_endpoint(
    session: AsyncSession = DBSessionDep,
    file: UploadFile = File(...),
    label: str = Form(...),
    environment: AccountEnvironment = Form(default=AccountEnvironment.test),
    telegram_api_id: int = Form(...),
    telegram_api_hash: str = Form(...),
    device_label: str = Form(default="Imported"),
    system_version: str = Form(default="Android 14"),
    app_version: str = Form(default="10.14.5"),
    lang_code: str = Form(default="en"),
) -> Account:
    data = await file.read()
    path = session_import_service.materialize_upload_to_temp(data, ".session")
    try:
        return await session_import_service.import_sqlite_session_file(
            session,
            file_path=path,
            label=label,
            environment=environment,
            telegram_api_id=telegram_api_id,
            telegram_api_hash=telegram_api_hash,
            device_label=device_label,
            system_version=system_version,
            app_version=app_version,
            lang_code=lang_code,
        )
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass


@app.patch("/accounts/{account_id}/tags", response_model=AccountRead, dependencies=[AdminDep])
async def update_account_tags_endpoint(
    account_id: UUID,
    payload: AccountTagsUpdate,
    session: AsyncSession = DBSessionDep,
) -> Account:
    return await update_account_tags(session, account_id, payload.tags)


@app.patch("/accounts/{account_id}/schedule", response_model=AccountRead, dependencies=[AdminDep])
async def update_account_schedule_endpoint(
    account_id: UUID,
    payload: AccountScheduleUpdate,
    session: AsyncSession = DBSessionDep,
) -> Account:
    return await update_account_schedule(
        session,
        account_id,
        activity_timezone=payload.activity_timezone,
        sleep_window_start=payload.sleep_window_start,
        sleep_window_end=payload.sleep_window_end,
    )


@app.post("/admin/cross-warmup/run", dependencies=[AdminDep])
async def cross_warmup_run_endpoint(max_pairs: int = Query(default=3, ge=1, le=20)) -> dict[str, object]:
    from userbot_stand.services.cross_warmup import run_cross_warmup_round

    results = await run_cross_warmup_round(max_pairs=max_pairs)
    return {"results": results}


@app.post(
    "/accounts/{account_id}/spambot-check",
    dependencies=[AdminDep],
)
async def spambot_check_endpoint(
    account_id: UUID,
    session: AsyncSession = DBSessionDep,
) -> dict[str, str | None]:
    from userbot_stand.services.spambot_parser import parse_spambot_reply

    account = await get_account(session, account_id)
    profile = await get_client_profile(session, account_id)
    account_session = await get_account_session(session, account_id)
    proxy = await get_bound_proxy(session, account_id)
    if not profile or not account_session.session_blob:
        raise HTTPException(status_code=409, detail="Account not ready")
    gateway = TelegramGateway()
    hint = await gateway.fetch_spambot_hint(
        account=account,
        profile=profile,
        session_blob=account_session.session_blob,
        proxy=proxy,
    )
    verdict = parse_spambot_reply(hint)
    account.spam_restricted_until = verdict.restricted_until
    await session.commit()
    return {
        "hint": hint,
        "is_limited": str(verdict.is_limited),
        "restricted_until": (
            verdict.restricted_until.isoformat() if verdict.restricted_until else None
        ),
    }


@app.post("/proxies/bulk", response_model=list[OutboundProxyRead], dependencies=[AdminDep])
async def bulk_proxies_endpoint(
    payload: ProxyBulkCreateRequest,
    session: AsyncSession = DBSessionDep,
) -> list[OutboundProxy]:
    lines = [ln for ln in payload.lines.splitlines() if ln.strip()]
    return await bulk_create_proxies(session, lines)


@app.post(
    "/accounts/{account_id}/memory/ingest",
    dependencies=[AdminDep],
)
async def memory_ingest_endpoint(
    account_id: UUID,
    payload: MemoryIngestRequest,
    session: AsyncSession = DBSessionDep,
) -> dict[str, str]:
    _ = await get_account(session, account_id)
    embedder = OpenAIEmbeddingClient()
    vector = await embedder.embed(payload.text)
    await ingest_semantic_chunk(
        session,
        account_id=account_id,
        text=payload.text,
        source=payload.source,
        embedding=vector,
    )
    return {"status": "ok"}


@app.post(
    "/accounts/{account_id}/dialog-buffer",
    dependencies=[AdminDep],
)
async def dialog_buffer_append_endpoint(
    account_id: UUID,
    payload: MemoryIngestRequest,
) -> dict[str, str]:
    await append_redis_message(
        account_id, role="operator", text=payload.text, meta={"source": payload.source}
    )
    return {"status": "ok"}


@app.post("/accounts/{account_id}/join", dependencies=[AdminDep])
async def join_endpoint(
    account_id: UUID,
    payload: JoinRequest,
    session: AsyncSession = DBSessionDep,
) -> dict[str, str]:
    _ = await get_account(session, account_id)
    await queue.enqueue(
        queue.QueueTopics.join_jobs,
        {
            "account_id": str(account_id),
            "target": payload.target,
            "join_type": payload.join_type,
        },
    )
    return {"status": "queued", "target": payload.target, "join_type": payload.join_type}


@app.post("/auth/start", response_model=AuthStartResponse, dependencies=[AdminDep])
async def start_auth(payload: LoginStartRequest, session: AsyncSession = DBSessionDep) -> AuthStartResponse:
    account = await get_account(session, payload.account_id)
    profile = await get_client_profile(session, payload.account_id)
    if profile is None:
        raise HTTPException(status_code=409, detail="Client profile must be configured before login")
    await queue.enqueue(queue.QueueTopics.auth_requests, {"account_id": str(payload.account_id), "step": "start"})
    db_session = await get_account_session(session, payload.account_id)
    return AuthStartResponse(
        account_id=payload.account_id,
        auth_step=db_session.auth_step,
        requested_at=db_session.auth_requested_at,
        expires_at=db_session.auth_expires_at,
        masked_phone=f"{account.phone_number[:2]}***{account.phone_number[-2:]}",
    )


@app.post("/auth/{account_id}/complete", response_model=AuthCompleteResponse, dependencies=[AdminDep])
async def complete_auth(
    account_id: UUID,
    payload: LoginCodeComplete,
    session: AsyncSession = DBSessionDep,
) -> AuthCompleteResponse:
    account = await get_account(session, account_id)
    await queue.enqueue(
        queue.QueueTopics.auth_requests,
        {"account_id": str(account_id), "step": "complete", "code": payload.code, "password": payload.password},
    )
    db_session = await get_account_session(session, account_id)
    return AuthCompleteResponse(
        account_id=account_id,
        auth_step=db_session.auth_step,
        status=account.status,
        requires_password=db_session.auth_step.value == "password_required",
        error=db_session.last_error,
    )


def run() -> None:
    port = int(os.environ.get("API_PORT", "8000"))
    uvicorn.run("userbot_stand.api.main:app", host="0.0.0.0", port=port, reload=False)


if __name__ == "__main__":
    run()
