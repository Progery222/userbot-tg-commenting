"""Per-account daily quotas in Redis (joins, messages, comments).

Counters live under `acc:{account_id}:{scope}:{utc_date}` and expire at UTC midnight + 1 day.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from uuid import UUID

from userbot_stand.services import queue


class DailyLimitExceeded(Exception):
    def __init__(self, scope: str, current: int, limit: int) -> None:
        super().__init__(f"Daily limit exceeded for {scope}: {current}/{limit}")
        self.scope = scope
        self.current = current
        self.limit = limit


@dataclass(frozen=True)
class QuotaCheck:
    scope: str
    current: int
    limit: int

    @property
    def allowed(self) -> bool:
        return self.current <= self.limit


def _today_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _seconds_until_midnight_utc() -> int:
    now = datetime.now(timezone.utc)
    tomorrow = (now + timedelta(days=1)).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    return max(60, int((tomorrow - now).total_seconds()) + 60)


def _key(account_id: UUID, scope: str) -> str:
    return f"acc:{account_id}:{scope}:{_today_utc()}"


async def get_count(account_id: UUID, scope: str) -> int:
    r = queue.get_redis()
    raw = await r.get(_key(account_id, scope))
    return int(raw) if raw else 0


async def increment(account_id: UUID, scope: str) -> int:
    """Atomically increment today's counter, set TTL on first hit."""
    r = queue.get_redis()
    key = _key(account_id, scope)
    pipe = r.pipeline()
    pipe.incr(key)
    pipe.expire(key, _seconds_until_midnight_utc(), nx=True)
    results = await pipe.execute()
    return int(results[0])


async def check_quota(account_id: UUID, scope: str, limit: int) -> QuotaCheck:
    """Check the current counter without incrementing. Limit <= 0 disables the gate."""
    if limit <= 0:
        return QuotaCheck(scope=scope, current=0, limit=limit)
    current = await get_count(account_id, scope)
    return QuotaCheck(scope=scope, current=current, limit=limit)


async def reserve(account_id: UUID, scope: str, limit: int) -> int:
    """Increment then enforce — raises DailyLimitExceeded after the limit slot is taken."""
    new_value = await increment(account_id, scope)
    if limit > 0 and new_value > limit:
        raise DailyLimitExceeded(scope=scope, current=new_value, limit=limit)
    return new_value


def _flood_streak_key(account_id: UUID, scope: str) -> str:
    return f"flood:{account_id}:{scope}:streak"


async def bump_flood_streak(account_id: UUID, scope: str, max_factor: int = 32) -> int:
    """Increment consecutive flood streak for (account, scope) and return its multiplier.

    Multiplier = 2^(streak-1), clamped to max_factor. TTL 7 days — long enough that
    repeated incidents within a week keep escalating, but resets on a quiet week.
    """
    r = queue.get_redis()
    key = _flood_streak_key(account_id, scope)
    pipe = r.pipeline()
    pipe.incr(key)
    pipe.expire(key, 7 * 24 * 3600)
    results = await pipe.execute()
    streak = int(results[0])
    multiplier = min(max_factor, 1 << max(0, streak - 1))
    return multiplier


async def reset_flood_streak(account_id: UUID, scope: str) -> None:
    """Reset streak counter on a successful action — back to multiplier=1 next time."""
    r = queue.get_redis()
    await r.delete(_flood_streak_key(account_id, scope))


async def get_flood_streak(account_id: UUID, scope: str) -> int:
    r = queue.get_redis()
    raw = await r.get(_flood_streak_key(account_id, scope))
    return int(raw) if raw else 0
