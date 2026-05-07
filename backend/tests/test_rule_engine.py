from datetime import datetime, timezone
from unittest.mock import patch

import pytest

from userbot_stand.services.rule_engine import (
    evaluate_conditions,
    execute_actions,
)


def test_regex_condition_matches_text() -> None:
    assert evaluate_conditions(
        [{"type": "regex", "field": "text", "pattern": r"crypto"}],
        {"text": "We discuss CRYPTO today"},
    ) is True


def test_regex_condition_default_field_is_text() -> None:
    assert evaluate_conditions(
        [{"type": "regex", "pattern": r"^hello"}],
        {"text": "hello world"},
    ) is True


def test_regex_condition_no_match() -> None:
    assert evaluate_conditions(
        [{"type": "regex", "pattern": r"\bspam\b"}],
        {"text": "clean text"},
    ) is False


def test_account_status_condition() -> None:
    assert evaluate_conditions(
        [{"type": "account_status", "status": "connected"}],
        {"account_status": "connected"},
    ) is True
    assert evaluate_conditions(
        [{"type": "account_status", "status": "connected"}],
        {"account_status": "error"},
    ) is False


def test_unknown_condition_fails_safely() -> None:
    assert evaluate_conditions(
        [{"type": "magic", "spell": "?"}],
        {"text": "x"},
    ) is False


def test_empty_conditions_pass() -> None:
    assert evaluate_conditions([], {"text": "x"}) is True
    assert evaluate_conditions(None, {"text": "x"}) is True


def test_time_window_condition() -> None:
    fake_now = datetime(2026, 5, 5, 12, 30, tzinfo=timezone.utc)
    with patch("userbot_stand.services.rule_engine.datetime") as dt_mock:
        dt_mock.now.return_value = fake_now
        # Inside window
        assert evaluate_conditions(
            [{"type": "time_window", "start": "09:00", "end": "18:00"}], {}
        ) is True
        # Outside window
        assert evaluate_conditions(
            [{"type": "time_window", "start": "20:00", "end": "23:00"}], {}
        ) is False


def test_multiple_conditions_all_must_pass() -> None:
    ctx = {"text": "buy crypto", "account_status": "connected"}
    assert evaluate_conditions(
        [
            {"type": "regex", "pattern": r"crypto"},
            {"type": "account_status", "status": "connected"},
        ],
        ctx,
    ) is True
    assert evaluate_conditions(
        [
            {"type": "regex", "pattern": r"crypto"},
            {"type": "account_status", "status": "error"},
        ],
        ctx,
    ) is False


@pytest.mark.asyncio
async def test_execute_log_action() -> None:
    out = await execute_actions(
        [{"type": "Log", "message": "matched"}],
        {"text": "x"},
    )
    assert out == [{"action": "log", "message": "matched"}]


@pytest.mark.asyncio
async def test_execute_ignore_action() -> None:
    out = await execute_actions([{"type": "Ignore"}], {})
    assert out == [{"action": "ignore"}]


@pytest.mark.asyncio
async def test_execute_unknown_action_skipped() -> None:
    out = await execute_actions(
        [{"type": "Detonate"}, {"type": "Log", "message": "ok"}],
        {},
    )
    assert out == [{"action": "log", "message": "ok"}]


@pytest.mark.asyncio
async def test_execute_empty_returns_empty() -> None:
    assert await execute_actions([], {}) == []
    assert await execute_actions(None, {}) == []
