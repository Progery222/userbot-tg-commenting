"""Trigger → Conditions → Actions rule executor.

Designed to be called by Telethon listeners (CommentScenario, PM, mention) when
a relevant event lands. Conditions/actions are tiny dispatch tables — extend by
adding new keys to `_CONDITIONS` and `_ACTIONS`.
"""

from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import select

from userbot_stand.db.models import RuleEngineRule
from userbot_stand.db.session import SessionLocal

logger = logging.getLogger(__name__)

TriggerName = str  # "OnNewPost" | "OnNewPrivateMessage" | "OnMention"


# ---- conditions ----------------------------------------------------------

def _cond_regex(spec: dict, ctx: dict) -> bool:
    field = spec.get("field", "text")
    pattern = spec.get("pattern", "")
    if not pattern:
        return False
    value = str(ctx.get(field, ""))
    return re.search(pattern, value, flags=re.IGNORECASE | re.MULTILINE) is not None


def _cond_time_window(spec: dict, _ctx: dict) -> bool:
    start = spec.get("start", "00:00")
    end = spec.get("end", "23:59")
    now = datetime.now(timezone.utc).strftime("%H:%M")
    return start <= now <= end


def _cond_account_status(spec: dict, ctx: dict) -> bool:
    expected = spec.get("status")
    actual = ctx.get("account_status")
    return expected is None or expected == actual


_CONDITIONS = {
    "regex": _cond_regex,
    "time_window": _cond_time_window,
    "account_status": _cond_account_status,
}


def evaluate_conditions(conditions: list[dict], ctx: dict) -> bool:
    for cond in conditions or []:
        kind = cond.get("type")
        impl = _CONDITIONS.get(kind)
        if impl is None:
            logger.warning("Unknown condition type %s — treating as fail", kind)
            return False
        if not impl(cond, ctx):
            return False
    return True


# ---- actions -------------------------------------------------------------

async def _action_ignore(_spec: dict, _ctx: dict) -> dict:
    return {"action": "ignore"}


async def _action_log(spec: dict, ctx: dict) -> dict:
    logger.info(
        "rule action=log msg=%s ctx_keys=%s",
        spec.get("message", ""),
        sorted(ctx.keys()),
    )
    return {"action": "log", "message": spec.get("message", "")}


_ACTIONS = {
    "Ignore": _action_ignore,
    "Log": _action_log,
}


async def execute_actions(actions: list[dict], ctx: dict) -> list[dict]:
    results: list[dict] = []
    for act in actions or []:
        kind = act.get("type")
        impl = _ACTIONS.get(kind)
        if impl is None:
            logger.warning("Unknown action type %s — skipped", kind)
            continue
        try:
            results.append(await impl(act, ctx))
        except Exception:
            logger.exception("Action %s failed", kind)
    return results


# ---- public entry point --------------------------------------------------

async def fire(trigger: TriggerName, ctx: dict, account_id: UUID | None = None) -> list[dict]:
    """Find active rules for `trigger`, evaluate, execute matching actions."""
    async with SessionLocal() as session:
        result = await session.execute(
            select(RuleEngineRule)
            .where(RuleEngineRule.is_active.is_(True))
            .order_by(RuleEngineRule.priority.desc())
        )
        rules = [r for r in result.scalars().all() if r.trigger.get("type") == trigger]

    matched: list[dict] = []
    account_tags = ctx.get("account_tags") or []
    for rule in rules:
        if rule.account_tags and not (set(rule.account_tags) & set(account_tags)):
            continue
        if not evaluate_conditions(rule.conditions or [], ctx):
            continue
        results = await execute_actions(rule.actions or [], ctx)
        matched.append({"rule": str(rule.id), "results": results})
    if matched:
        logger.info("rule_engine.fire trigger=%s matched=%d", trigger, len(matched))
    return matched
