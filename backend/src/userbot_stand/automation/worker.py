from __future__ import annotations

import asyncio
import logging
from uuid import UUID

from sqlalchemy import select

from userbot_stand.config import get_settings
from userbot_stand.db.models import Account, AccountEnvironment, AccountSession, AccountStatus, AuthStep, DetectedPost, DiscussionTarget, Scenario, TargetChannel, TargetType, TargetValidationStatus
from userbot_stand.db.session import SessionLocal, init_db
from userbot_stand.integrations.openai_client import OpenAIDraftGenerator, OpenAIEmbeddingClient
from userbot_stand.services.control_plane import approve_draft, create_draft, release_expired_cooldowns
from userbot_stand.services.dialog_memory import (
    append_redis_message,
    load_redis_buffer,
    retrieve_relevant,
)
from userbot_stand.services.queue import QueueTopics, dequeue, enqueue

logger = logging.getLogger(__name__)


async def _eligible_accounts(session, scenario: Scenario) -> list[Account]:
    account_ids = [UUID(item) for item in scenario.account_ids]
    tag_set = set(scenario.account_tags or [])
    if not account_ids and not tag_set:
        return []

    by_id_result = (
        await session.execute(
            select(Account).where(
                Account.id.in_(account_ids),
                Account.status == AccountStatus.connected,
            )
        )
        if account_ids
        else None
    )
    by_id: list[Account] = list(by_id_result.scalars().all()) if by_id_result else []

    by_tag: list[Account] = []
    if tag_set:
        all_connected = await session.execute(
            select(Account).where(Account.status == AccountStatus.connected)
        )
        for acc in all_connected.scalars().all():
            if set(acc.tags or []) & tag_set:
                by_tag.append(acc)

    seen: set = set()
    accounts: list[Account] = []
    for acc in (*by_id, *by_tag):
        if acc.id in seen:
            continue
        seen.add(acc.id)
        accounts.append(acc)

    filtered_accounts: list[Account] = []
    for account in accounts:
        session_result = await session.execute(select(AccountSession).where(AccountSession.account_id == account.id))
        account_session = session_result.scalar_one_or_none()
        if account_session is None or account_session.auth_step != AuthStep.authorized or not account_session.session_blob:
            continue
        filtered_accounts.append(account)
    settings = get_settings()
    if settings.production_actions_enabled:
        return filtered_accounts
    return [account for account in filtered_accounts if account.environment == AccountEnvironment.test]


async def process_draft_request(payload: dict) -> None:
    post_id = UUID(payload["post_id"])
    generator = OpenAIDraftGenerator()
    embedder = OpenAIEmbeddingClient()
    async with SessionLocal() as session:
        await release_expired_cooldowns(session)
        post_result = await session.execute(select(DetectedPost).where(DetectedPost.id == post_id))
        post = post_result.scalar_one()
        channel_result = await session.execute(select(TargetChannel).where(TargetChannel.id == post.channel_id))
        target_channel = channel_result.scalar_one()
        if target_channel.validation_status != TargetValidationStatus.valid:
            logger.warning(
                "Draft request skipped: target %s not valid for post %s",
                post.channel_id,
                post_id,
            )
            return
        scenario_result = await session.execute(select(Scenario).where(Scenario.is_active.is_(True)))
        post_channel_key = str(post.channel_id)
        scenarios = [
            scenario
            for scenario in scenario_result.scalars().all()
            if post_channel_key in scenario.channel_ids
        ]
        if not scenarios:
            logger.warning(
                "Draft request skipped: no active scenario lists channel %s (post %s)",
                post_channel_key,
                post_id,
            )
            return
        discussion_result = await session.execute(select(DiscussionTarget).where(DiscussionTarget.channel_id == post.channel_id))
        discussion_target = discussion_result.scalar_one_or_none()
        if discussion_target is None and target_channel.target_type != TargetType.group_chat:
            logger.warning(
                "Draft request skipped: discussion row missing for target %s (post %s)",
                post.channel_id,
                post_id,
            )
            return
        post_embedding = await embedder.embed(post.message_text or "")
        for scenario in scenarios:
            accounts = await _eligible_accounts(session, scenario)
            for account in accounts[: scenario.reaction_count]:
                relevant_chunks = await retrieve_relevant(
                    session,
                    account_id=account.id,
                    query_embedding=post_embedding,
                    k=5,
                )
                relevant_texts = [c.text for c in relevant_chunks]
                recent_buffer = await load_redis_buffer(account.id)
                recent_dialog = [
                    {"role": m.get("role", "user"), "text": m.get("text", "")}
                    for m in recent_buffer[-10:]
                ]
                text, meta = await generator.generate(
                    prompt_template=scenario.prompt_template,
                    post_text=post.message_text or "",
                    account_label=account.label,
                    relevant_memory=relevant_texts,
                    recent_dialog=recent_dialog,
                )
                await append_redis_message(
                    account.id,
                    role="post",
                    text=post.message_text or "",
                    meta={"channel_id": str(post.channel_id), "post_id": str(post.id)},
                )
                await append_redis_message(
                    account.id,
                    role="self",
                    text=text,
                    meta={"scenario_id": str(scenario.id)},
                )
                # Channel mode: entity=канал, comment_to=post_id → Telethon сам
                # резолвит linked discussion и шлёт в тред.
                # Discussion-group mode: entity=группа (мы уже там), reply_to=msg_id
                # корня треда (= форвард поста канала в группу).
                if target_channel.target_type in (
                    TargetType.discussion_group,
                    TargetType.group_chat,
                ):
                    publish_meta = {
                        "discussion_entity": target_channel.telegram_channel_id,
                        "reply_to": post.telegram_post_id,
                    }
                else:
                    publish_meta = {
                        "discussion_entity": target_channel.telegram_channel_id,
                        "comment_to": post.telegram_post_id,
                    }
                draft = await create_draft(
                    session,
                    scenario_id=scenario.id,
                    post_id=post.id,
                    account_id=account.id,
                    content=text,
                    generation_meta={**meta, **publish_meta},
                )
                if not scenario.approval_required:
                    job = await approve_draft(session, draft.id)
                    await enqueue(QueueTopics.publish_jobs, {"job_id": str(job.id)})


async def main() -> None:
    await init_db()
    while True:
        payload = await dequeue(QueueTopics.draft_requests, timeout_seconds=2)
        if payload is None:
            await asyncio.sleep(1)
            continue
        await process_draft_request(payload)


def run() -> None:
    asyncio.run(main())


if __name__ == "__main__":
    run()
