import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from userbot_stand.db.base import Base
from userbot_stand.db.models import AccountStatus, PublishJob, PublishJobStatus
from userbot_stand.schemas.entities import AccountCreate, ClientProfileCreate, DetectedPostCreate, ScenarioCreate, TargetChannelCreate
from userbot_stand.services.control_plane import (
    approve_draft,
    complete_account_authorization,
    create_account,
    create_detected_post,
    create_draft,
    create_scenario,
    create_target_channel,
    upsert_client_profile,
)
import userbot_stand.worker.telegram_worker as telegram_worker_module
from userbot_stand.worker.telegram_worker import handle_publish_job


@pytest.fixture
async def session_factory():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    yield factory
    await engine.dispose()


@pytest.mark.asyncio
async def test_publish_job_blocks_without_discussion_target(session_factory, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(telegram_worker_module, "SessionLocal", session_factory)
    async with session_factory() as session:
        account = await create_account(session, AccountCreate(label="acc-publish", phone_number="+10000000005"))
        await upsert_client_profile(
            session,
            account.id,
            ClientProfileCreate(
                app_version="1.0.0",
                system_version="Windows 11",
                device_label="Desktop",
            ),
        )
        await complete_account_authorization(
            session,
            account_id=account.id,
            session_string="authorized-session",
            dc_id=2,
            server_address="149.154.167.40",
            port=443,
        )
        account.status = AccountStatus.connected
        target = await create_target_channel(
            session,
            TargetChannelCreate(title="Main channel", telegram_channel_id="-100777"),
        )
        scenario = await create_scenario(
            session,
            ScenarioCreate(
                name="scenario-blocked",
                prompt_template="Prompt",
                publish_delay_seconds=0,
                channel_ids=[target.id],
                account_ids=[account.id],
            ),
        )
        post, _ = await create_detected_post(
            session,
            DetectedPostCreate(channel_id=target.id, telegram_post_id="11", message_text="hello", raw_payload={}),
        )
        draft = await create_draft(
            session,
            scenario_id=scenario.id,
            post_id=post.id,
            account_id=account.id,
            content="draft",
            generation_meta={"comment_to": "11"},
        )
        job = await approve_draft(session, draft.id)

    await handle_publish_job({"job_id": str(job.id)})

    async with session_factory() as session:
        refreshed = await session.get(PublishJob, job.id)
        assert refreshed is not None
        assert refreshed.status == PublishJobStatus.blocked_config
        assert refreshed.last_error == "Discussion target is missing"
