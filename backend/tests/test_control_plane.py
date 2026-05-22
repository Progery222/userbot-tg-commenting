from datetime import timedelta

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from userbot_stand.db.base import Base
from userbot_stand.db.models import AccountStatus, AuthStep, CooldownScope, DraftStatus
from userbot_stand.schemas.entities import AccountCreate, ClientProfileCreate, DetectedPostCreate, ScenarioCreate, TargetChannelCreate
from userbot_stand.services.control_plane import (
    approve_draft,
    complete_account_authorization,
    create_account,
    create_cooldown,
    create_detected_post,
    create_draft,
    create_scenario,
    create_target_channel,
    get_account_session,
    lock_client_profile,
    record_auth_code_requested,
    upsert_client_profile,
)
from userbot_stand.services.security import decrypt_bytes, encrypt_bytes


@pytest.fixture
async def session() -> AsyncSession:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    async with session_factory() as session:
        yield session
    await engine.dispose()


@pytest.mark.asyncio
async def test_encrypt_roundtrip() -> None:
    payload = b"session-string"
    encrypted = encrypt_bytes(payload)
    assert encrypted != payload
    assert decrypt_bytes(encrypted) == payload


@pytest.mark.asyncio
async def test_account_profile_and_cooldown_flow(session: AsyncSession) -> None:
    account = await create_account(
        session,
        AccountCreate(label="acc-1", phone_number="+10000000001"),
    )
    profile = await upsert_client_profile(
        session,
        account.id,
        ClientProfileCreate(
            app_version="1.0.0",
            system_version="macOS 14.0",
            device_label="MacBook Pro",
        ),
    )
    locked = await lock_client_profile(session, account.id)
    assert profile.account_id == account.id
    assert locked.locked_at is not None

    cooldown = await create_cooldown(
        session,
        account_id=account.id,
        scope=CooldownScope.comment,
        wait_seconds=120,
        source_error="FloodWaitError: 120",
    )
    assert cooldown.wait_seconds == 120

    refreshed = await session.get(type(account), account.id)
    assert refreshed is not None
    assert refreshed.status == AccountStatus.cooldown


@pytest.mark.asyncio
async def test_auth_state_and_session_persistence(session: AsyncSession) -> None:
    account = await create_account(
        session,
        AccountCreate(label="acc-auth", phone_number="+10000000003"),
    )
    await upsert_client_profile(
        session,
        account.id,
        ClientProfileCreate(
            app_version="1.0.0",
            system_version="Ubuntu 24.04",
            device_label="ThinkPad",
        ),
    )
    pending = await record_auth_code_requested(
        session,
        account_id=account.id,
        phone_code_hash="hash-123",
        session_string="pending-session",
        dc_id=2,
        server_address="149.154.167.40",
        port=443,
        expires_in_seconds=300,
    )
    assert pending.auth_step == AuthStep.code_requested
    assert pending.phone_code_hash == "hash-123"

    authorized = await complete_account_authorization(
        session,
        account_id=account.id,
        session_string="final-session",
        dc_id=2,
        server_address="149.154.167.40",
        port=443,
    )
    restored = await get_account_session(session, account.id)
    assert authorized.auth_step == AuthStep.authorized
    assert decrypt_bytes(restored.session_blob) == b"final-session"


@pytest.mark.asyncio
async def test_approval_creates_publish_job(session: AsyncSession) -> None:
    account = await create_account(
        session,
        AccountCreate(label="acc-2", phone_number="+10000000002"),
    )
    account.status = AccountStatus.connected
    await upsert_client_profile(
        session,
        account.id,
        ClientProfileCreate(
            app_version="1.0.0",
            system_version="Windows 11",
            device_label="Desktop",
        ),
    )
    target = await create_target_channel(
        session,
        TargetChannelCreate(
            title="Main channel",
            telegram_channel_id="-100123",
            username="main_channel",
            discussion_chat_id="-100999",
            discussion_title="Discussion",
        ),
    )
    scenario = await create_scenario(
        session,
        ScenarioCreate(
            name="default",
            prompt_template="You are a tester",
            reaction_count=1,
            publish_delay_seconds=30,
            channel_ids=[target.id],
            account_ids=[account.id],
        ),
    )
    post, _ = await create_detected_post(
        session,
        DetectedPostCreate(
            channel_id=target.id,
            telegram_post_id="42",
            discussion_message_id="42",
            message_text="hello world",
            raw_payload={},
        ),
    )
    draft = await create_draft(
        session,
        scenario_id=scenario.id,
        post_id=post.id,
        account_id=account.id,
        content="draft text",
        generation_meta={"discussion_entity": "-100999", "comment_to": "42"},
    )
    job = await approve_draft(session, draft.id)

    assert draft.status == DraftStatus.approved
    assert job.account_id == account.id
    assert job.not_before > job.created_at
    assert job.not_before - job.created_at <= timedelta(seconds=31)


@pytest.mark.asyncio
async def test_detected_post_and_draft_are_idempotent(session: AsyncSession) -> None:
    account = await create_account(session, AccountCreate(label="acc-dup", phone_number="+10000000004"))
    target = await create_target_channel(
        session,
        TargetChannelCreate(title="Dup channel", telegram_channel_id="-100555"),
    )
    scenario = await create_scenario(
        session,
        ScenarioCreate(
            name="dup-scenario",
            prompt_template="Prompt",
            channel_ids=[target.id],
            account_ids=[account.id],
        ),
    )
    post_one, new_one = await create_detected_post(
        session,
        DetectedPostCreate(channel_id=target.id, telegram_post_id="99", message_text="hello", raw_payload={}),
    )
    post_two, new_two = await create_detected_post(
        session,
        DetectedPostCreate(channel_id=target.id, telegram_post_id="99", message_text="hello", raw_payload={}),
    )
    assert new_one is True
    assert new_two is False
    draft_one = await create_draft(
        session,
        scenario_id=scenario.id,
        post_id=post_one.id,
        account_id=account.id,
        content="same draft",
        generation_meta={"discussion_entity": "-100999", "comment_to": "99"},
    )
    draft_two = await create_draft(
        session,
        scenario_id=scenario.id,
        post_id=post_two.id,
        account_id=account.id,
        content="same draft",
        generation_meta={"discussion_entity": "-100999", "comment_to": "99"},
    )
    assert post_one.id == post_two.id
    assert draft_one.id == draft_two.id
