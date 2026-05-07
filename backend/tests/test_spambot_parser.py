from datetime import datetime, timezone

import pytest

from userbot_stand.services.spambot_parser import parse_spambot_reply


@pytest.mark.asyncio
async def test_no_limit_marker() -> None:
    v = parse_spambot_reply("Good news, no limits are currently applied to your account.")
    assert v.is_limited is False
    assert v.restricted_until is None


@pytest.mark.asyncio
async def test_free_as_a_bird() -> None:
    v = parse_spambot_reply("You're free as a bird! Continue using Telegram.")
    assert v.is_limited is False


@pytest.mark.asyncio
async def test_parses_pm_date() -> None:
    text = "Your account is now limited until April 7, 2026, at 12:00 PM UTC due to spam reports."
    v = parse_spambot_reply(text)
    assert v.is_limited is True
    assert v.restricted_until == datetime(2026, 4, 7, 12, 0, tzinfo=timezone.utc)


@pytest.mark.asyncio
async def test_parses_am_midnight() -> None:
    text = "Restricted until January 1, 2026, at 12:00 AM."
    v = parse_spambot_reply(text)
    assert v.is_limited is True
    assert v.restricted_until == datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc)


@pytest.mark.asyncio
async def test_parses_date_without_time() -> None:
    v = parse_spambot_reply("limited until December 31, 2026")
    assert v.is_limited is True
    assert v.restricted_until == datetime(2026, 12, 31, 0, 0, tzinfo=timezone.utc)


@pytest.mark.asyncio
async def test_indefinite_block_without_date() -> None:
    """No date but reads as a violation → far-future restricted_until."""
    v = parse_spambot_reply("Your account has been restricted due to terms of service violation.")
    assert v.is_limited is True
    assert v.restricted_until is not None
    delta = v.restricted_until - datetime.now(timezone.utc)
    assert 25 <= delta.days <= 31


@pytest.mark.asyncio
async def test_empty_text() -> None:
    v = parse_spambot_reply(None)
    assert v.is_limited is False
    assert v.raw_excerpt == ""


@pytest.mark.asyncio
async def test_unrelated_message_treated_as_unrestricted() -> None:
    v = parse_spambot_reply("Hi there, how can I help?")
    assert v.is_limited is False
