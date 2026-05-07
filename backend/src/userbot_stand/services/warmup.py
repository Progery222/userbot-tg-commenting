"""Warm-up tiers cap actions for new accounts to imitate gradual ramp-up.

Tier table (UTC days since `account.created_at`):

    days 0-2   freeze    — passive only, all action caps = 0
    days 3-6   soft      — small daily quotas
    days 7-13  ramp      — medium quotas
    days 14+   mature    — fall back to global config limits
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Literal

from userbot_stand.config import Settings
from userbot_stand.db.models import Account


WarmupTier = Literal["freeze", "soft", "ramp", "mature"]

Scope = Literal["joins", "messages", "comments"]


@dataclass(frozen=True)
class WarmupCaps:
    tier: WarmupTier
    age_days: int
    joins: int
    messages: int
    comments: int

    def for_scope(self, scope: Scope) -> int:
        return getattr(self, scope)


_TIER_TABLE: dict[WarmupTier, dict[Scope, int]] = {
    "freeze": {"joins": 0, "messages": 0, "comments": 0},
    "soft":   {"joins": 2, "messages": 30, "comments": 5},
    "ramp":   {"joins": 4, "messages": 100, "comments": 20},
}


def _account_age_days(created_at: datetime) -> int:
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)
    return max(0, (datetime.now(timezone.utc) - created_at).days)


def _tier_for_age(age_days: int) -> WarmupTier:
    if age_days < 3:
        return "freeze"
    if age_days < 7:
        return "soft"
    if age_days < 14:
        return "ramp"
    return "mature"


def get_warmup_caps(account: Account, settings: Settings) -> WarmupCaps:
    age = _account_age_days(account.created_at)
    tier = _tier_for_age(age)
    if tier == "mature":
        return WarmupCaps(
            tier=tier,
            age_days=age,
            joins=settings.daily_join_limit,
            messages=settings.daily_message_limit,
            comments=settings.daily_comment_limit,
        )
    table = _TIER_TABLE[tier]
    return WarmupCaps(
        tier=tier,
        age_days=age,
        joins=table["joins"],
        messages=table["messages"],
        comments=table["comments"],
    )


def effective_limit(account: Account, scope: Scope, settings: Settings) -> int:
    """Return min(global_limit, warmup_cap) for the scope."""
    caps = get_warmup_caps(account, settings)
    global_limits: dict[Scope, int] = {
        "joins": settings.daily_join_limit,
        "messages": settings.daily_message_limit,
        "comments": settings.daily_comment_limit,
    }
    return min(global_limits[scope], caps.for_scope(scope))
