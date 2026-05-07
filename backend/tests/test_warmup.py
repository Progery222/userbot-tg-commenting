from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from userbot_stand.config import Settings
from userbot_stand.services.warmup import (
    effective_limit,
    get_warmup_caps,
)


def _account_aged(days: int) -> SimpleNamespace:
    return SimpleNamespace(
        created_at=datetime.now(timezone.utc) - timedelta(days=days, hours=1),
    )


def _settings() -> Settings:
    return Settings(
        DAILY_JOIN_LIMIT=8,
        DAILY_MESSAGE_LIMIT=400,
        DAILY_COMMENT_LIMIT=80,
    )


@pytest.mark.asyncio
async def test_freeze_tier_caps_to_zero() -> None:
    caps = get_warmup_caps(_account_aged(0), _settings())
    assert caps.tier == "freeze"
    assert caps.joins == 0 and caps.messages == 0 and caps.comments == 0


@pytest.mark.asyncio
async def test_soft_tier() -> None:
    caps = get_warmup_caps(_account_aged(4), _settings())
    assert caps.tier == "soft"
    assert (caps.joins, caps.messages, caps.comments) == (2, 30, 5)


@pytest.mark.asyncio
async def test_ramp_tier() -> None:
    caps = get_warmup_caps(_account_aged(10), _settings())
    assert caps.tier == "ramp"
    assert (caps.joins, caps.messages, caps.comments) == (4, 100, 20)


@pytest.mark.asyncio
async def test_mature_tier_uses_settings() -> None:
    caps = get_warmup_caps(_account_aged(30), _settings())
    assert caps.tier == "mature"
    assert caps.joins == 8 and caps.comments == 80


@pytest.mark.asyncio
async def test_effective_limit_clamps_to_warmup_cap() -> None:
    s = _settings()
    # freeze tier: cap is 0, effective_limit must be 0 even though settings allow 80
    assert effective_limit(_account_aged(1), "comments", s) == 0
    # soft tier: cap=5 < settings.daily_comment_limit=80
    assert effective_limit(_account_aged(5), "comments", s) == 5
    # mature: limited by settings
    assert effective_limit(_account_aged(50), "comments", s) == 80


@pytest.mark.asyncio
async def test_naive_created_at_treated_as_utc() -> None:
    naive = (datetime.now(timezone.utc) - timedelta(days=4)).replace(tzinfo=None)
    acc = SimpleNamespace(created_at=naive)
    caps = get_warmup_caps(acc, _settings())
    assert caps.tier == "soft"
