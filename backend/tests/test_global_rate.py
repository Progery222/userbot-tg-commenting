import asyncio

import fakeredis
import fakeredis.aioredis
import pytest

from userbot_stand.services import global_rate, queue


@pytest.fixture(autouse=True)
def _patch_redis(monkeypatch):
    fake = fakeredis.aioredis.FakeRedis(
        server=fakeredis.FakeServer(), decode_responses=True
    )
    monkeypatch.setattr(queue, "_redis", fake, raising=False)
    monkeypatch.setattr(queue, "get_redis", lambda: fake)
    yield


@pytest.mark.asyncio
async def test_no_caps_returns_immediately() -> None:
    assert await global_rate.acquire("tg:noop", max_per_second=0, max_per_minute=0) is True


@pytest.mark.asyncio
async def test_within_caps_acquires() -> None:
    for _ in range(3):
        assert await global_rate.acquire("tg:send", max_per_second=10, max_per_minute=600) is True


@pytest.mark.asyncio
async def test_exceeds_per_second_times_out() -> None:
    """First call fills the slot, second exceeds and must hit the deadline."""
    assert await global_rate.acquire("tg:tight", max_per_second=1, max_per_minute=600) is True
    ok = await asyncio.wait_for(
        global_rate.acquire(
            "tg:tight", max_per_second=1, max_per_minute=600, timeout_seconds=0.01
        ),
        timeout=2.0,
    )
    assert ok is False
