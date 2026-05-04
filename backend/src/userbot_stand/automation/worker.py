from __future__ import annotations

import asyncio
from uuid import UUID

from sqlalchemy import select

from userbot_stand.config import get_settings
from userbot_stand.db.models import Account, AccountEnvironment, AccountSession, AccountStatus, AuthStep, DetectedPost, DiscussionTarget, Scenario, TargetChannel, TargetValidationStatus
from userbot_stand.db.session import SessionLocal, init_db
from userbot_stand.integrations.openai_client import OpenAIDraftGenerator
from userbot_stand.services.control_plane import create_draft, release_expired_cooldowns
from userbot_stand.services.queue import QueueTopics, dequeue


async def _eligible_accounts(session, scenario: Scenario) -> list[Account]:
    account_ids = [UUID(item) for item in scenario.account_ids]
    if not account_ids:
        return []
    result = await session.execute(
        select(Account).where(
            Account.id.in_(account_ids),
            Account.status == AccountStatus.connected,
        )
    )
    accounts = list(result.scalars().all())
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
    channel_id = payload["channel_id"]
    generator = OpenAIDraftGenerator()
    async with SessionLocal() as session:
        await release_expired_cooldowns(session)
        post_result = await session.execute(select(DetectedPost).where(DetectedPost.id == post_id))
        post = post_result.scalar_one()
        channel_result = await session.execute(select(TargetChannel).where(TargetChannel.id == post.channel_id))
        target_channel = channel_result.scalar_one()
        if target_channel.validation_status != TargetValidationStatus.valid:
            return
        scenario_result = await session.execute(select(Scenario).where(Scenario.is_active.is_(True)))
        scenarios = [
            scenario
            for scenario in scenario_result.scalars().all()
            if channel_id in scenario.channel_ids
        ]
        discussion_result = await session.execute(select(DiscussionTarget).where(DiscussionTarget.channel_id == post.channel_id))
        discussion_target = discussion_result.scalar_one_or_none()
        if discussion_target is None:
            return
        for scenario in scenarios:
            accounts = await _eligible_accounts(session, scenario)
            for account in accounts[: scenario.reaction_count]:
                text, meta = await generator.generate(
                    prompt_template=scenario.prompt_template,
                    post_text=post.message_text or "",
                    account_label=account.label,
                )
                await create_draft(
                    session,
                    scenario_id=scenario.id,
                    post_id=post.id,
                    account_id=account.id,
                    content=text,
                    generation_meta={
                        **meta,
                        "discussion_entity": discussion_target.telegram_chat_id if discussion_target else None,
                        "comment_to": post.telegram_post_id,
                    },
                )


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
