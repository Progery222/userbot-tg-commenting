import uuid

import fakeredis
import fakeredis.aioredis
import pytest

from userbot_stand.services import daily_limits, queue


@pytest.fixture(autouse=True)
def _patch_redis(monkeypatch):
    fake = fakeredis.aioredis.FakeRedis(
        server=fakeredis.FakeServer(), decode_responses=True
    )
    monkeypatch.setattr(queue, "_redis", fake, raising=False)
    monkeypatch.setattr(queue, "get_redis", lambda: fake)
    yield


@pytest.mark.asyncio
async def test_increment_starts_at_one() -> None:
    aid = uuid.uuid4()
    assert await daily_limits.increment(aid, "comments") == 1
    assert await daily_limits.increment(aid, "comments") == 2
    assert await daily_limits.get_count(aid, "comments") == 2


@pytest.mark.asyncio
async def test_separate_scopes_have_separate_buckets() -> None:
    aid = uuid.uuid4()
    await daily_limits.increment(aid, "joins")
    await daily_limits.increment(aid, "comments")
    assert await daily_limits.get_count(aid, "joins") == 1
    assert await daily_limits.get_count(aid, "comments") == 1


@pytest.mark.asyncio
async def test_check_quota_returns_state() -> None:
    aid = uuid.uuid4()
    await daily_limits.increment(aid, "comments")
    qc = await daily_limits.check_quota(aid, "comments", limit=5)
    assert qc.current == 1 and qc.limit == 5 and qc.allowed


@pytest.mark.asyncio
async def test_check_quota_zero_limit_disables_gate() -> None:
    aid = uuid.uuid4()
    await daily_limits.increment(aid, "joins")
    qc = await daily_limits.check_quota(aid, "joins", limit=0)
    # zero-limit short-circuit: returns current=0 and allowed
    assert qc.current == 0 and qc.allowed


@pytest.mark.asyncio
async def test_reserve_raises_after_limit() -> None:
    aid = uuid.uuid4()
    assert await daily_limits.reserve(aid, "comments", limit=2) == 1
    assert await daily_limits.reserve(aid, "comments", limit=2) == 2
    with pytest.raises(daily_limits.DailyLimitExceeded) as exc_info:
        await daily_limits.reserve(aid, "comments", limit=2)
    assert exc_info.value.scope == "comments"
    assert exc_info.value.limit == 2


@pytest.mark.asyncio
async def test_flood_streak_doubles() -> None:
    aid = uuid.uuid4()
    assert await daily_limits.bump_flood_streak(aid, "comment") == 1
    assert await daily_limits.bump_flood_streak(aid, "comment") == 2
    assert await daily_limits.bump_flood_streak(aid, "comment") == 4
    assert await daily_limits.bump_flood_streak(aid, "comment") == 8
    assert await daily_limits.get_flood_streak(aid, "comment") == 4


@pytest.mark.asyncio
async def test_flood_streak_clamps() -> None:
    aid = uuid.uuid4()
    last = 0
    for _ in range(10):
        last = await daily_limits.bump_flood_streak(aid, "comment", max_factor=8)
    assert last == 8


@pytest.mark.asyncio
async def test_reset_flood_streak() -> None:
    aid = uuid.uuid4()
    await daily_limits.bump_flood_streak(aid, "comment")
    await daily_limits.bump_flood_streak(aid, "comment")
    await daily_limits.reset_flood_streak(aid, "comment")
    assert await daily_limits.get_flood_streak(aid, "comment") == 0
    assert await daily_limits.bump_flood_streak(aid, "comment") == 1
