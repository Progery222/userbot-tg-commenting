"""Parse @SpamBot replies to extract spam-block expiry dates."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone


@dataclass(frozen=True)
class SpamBotVerdict:
    is_limited: bool
    restricted_until: datetime | None
    raw_excerpt: str


_GOOD_MARKERS = (
    "no limits",
    "free as a bird",
    "free as a free bird",
    "ограничен",  # negation will be on absence; handled via priority below
)

_DATE_PATTERN = re.compile(
    r"(?P<month>January|February|March|April|May|June|July|August|"
    r"September|October|November|December)\s+(?P<day>\d{1,2}),\s+(?P<year>\d{4})"
    r"(?:,?\s+at\s+(?P<hour>\d{1,2}):(?P<minute>\d{2})\s*(?P<ampm>AM|PM)?)?",
    re.IGNORECASE,
)

_MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
}


def parse_spambot_reply(text: str | None) -> SpamBotVerdict:
    if not text:
        return SpamBotVerdict(is_limited=False, restricted_until=None, raw_excerpt="")
    excerpt = text[:500]
    lowered = text.lower()

    if any(marker in lowered for marker in ("no limits", "free as a bird")):
        return SpamBotVerdict(is_limited=False, restricted_until=None, raw_excerpt=excerpt)

    match = _DATE_PATTERN.search(text)
    if match:
        month = _MONTHS[match.group("month").lower()]
        day = int(match.group("day"))
        year = int(match.group("year"))
        hour = int(match.group("hour")) if match.group("hour") else 0
        minute = int(match.group("minute")) if match.group("minute") else 0
        ampm = (match.group("ampm") or "").upper()
        if ampm == "PM" and hour < 12:
            hour += 12
        if ampm == "AM" and hour == 12:
            hour = 0
        try:
            until = datetime(year, month, day, hour, minute, tzinfo=timezone.utc)
        except ValueError:
            until = None
        return SpamBotVerdict(
            is_limited=True, restricted_until=until, raw_excerpt=excerpt
        )

    if any(
        word in lowered
        for word in ("limited", "restricted", "violation", "ограничен", "заблокирован")
    ):
        # Indefinite block — set far-future date so guard remains on until manual review.
        return SpamBotVerdict(
            is_limited=True,
            restricted_until=datetime.now(timezone.utc) + timedelta(days=30),
            raw_excerpt=excerpt,
        )

    return SpamBotVerdict(is_limited=False, restricted_until=None, raw_excerpt=excerpt)
