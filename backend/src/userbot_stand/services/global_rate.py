"""Cross-worker token-bucket-style rate limiter on Redis.

Used as a final guard before any Telegram API call. Counters live in fixed-second
and fixed-minute windows; a coroutine sleeps with jitter until both windows have a
free slot.
"""

from __future__ import annotations

import asyncio
import random
import time

from userbot_stand.services import queue


async def acquire(
    scope: str,
    *,
    max_per_second: int,
    max_per_minute: int,
    timeout_seconds: float = 30.0,
) -> bool:
    """Wait until the (scope, second) and (scope, minute) windows have free slots.

    Returns True on acquisition, False if `timeout_seconds` elapsed without progress.
    """
    if max_per_second <= 0 and max_per_minute <= 0:
        return True
    r = queue.get_redis()
    deadline = time.monotonic() + timeout_seconds
    while True:
        now = int(time.time())
        sec_key = f"rl:{scope}:s:{now}"
        min_key = f"rl:{scope}:m:{now // 60}"
        pipe = r.pipeline()
        pipe.incr(sec_key)
        pipe.expire(sec_key, 2)
        pipe.incr(min_key)
        pipe.expire(min_key, 70)
        sec, _, mn, _ = await pipe.execute()
        if (max_per_second <= 0 or int(sec) <= max_per_second) and (
            max_per_minute <= 0 or int(mn) <= max_per_minute
        ):
            return True
        if time.monotonic() >= deadline:
            return False
        await asyncio.sleep(0.15 + random.random() * 0.35)
