"""Optional sleep windows for proactive actions (local time)."""

from __future__ import annotations

import re
from datetime import datetime
from zoneinfo import ZoneInfo

from userbot_stand.db.models import Account


def _parse_hhmm(value: str | None) -> tuple[int, int] | None:
    if not value or not str(value).strip():
        return None
    m = re.match(r"^(\d{1,2}):(\d{2})$", str(value).strip())
    if not m:
        return None
    h, mn = int(m.group(1)), int(m.group(2))
    if h > 23 or mn > 59:
        return None
    return h, mn


def account_in_sleep_window(account: Account, when: datetime | None = None) -> bool:
    """Return True if current local time falls inside [start, end] night window."""
    start = _parse_hhmm(account.sleep_window_start)
    end = _parse_hhmm(account.sleep_window_end)
    if start is None or end is None:
        return False
    tz_name = (account.activity_timezone or "UTC").strip() or "UTC"
    try:
        tz = ZoneInfo(tz_name)
    except Exception:
        tz = ZoneInfo("UTC")
    now = datetime.now(tz) if when is None else when.astimezone(tz)
    cur = now.hour * 3600 + now.minute * 60 + now.second
    s = start[0] * 3600 + start[1] * 60
    e = end[0] * 3600 + end[1] * 60
    if s <= e:
        return s <= cur < e
    return cur >= s or cur < e
