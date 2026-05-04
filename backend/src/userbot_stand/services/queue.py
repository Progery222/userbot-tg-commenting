import json
from typing import Any

from redis.asyncio import Redis

from userbot_stand.config import get_settings


class QueueTopics:
    draft_requests = "queue:draft_requests"
    publish_jobs = "queue:publish_jobs"
    auth_requests = "queue:auth_requests"
    join_jobs = "queue:join_jobs"
    events = "stream:events"


_redis: Redis | None = None


def get_redis() -> Redis:
    global _redis
    if _redis is None:
        _redis = Redis.from_url(get_settings().redis_url, decode_responses=True)
    return _redis


async def enqueue(topic: str, payload: dict[str, Any]) -> None:
    redis = get_redis()
    await redis.rpush(topic, json.dumps(payload))


async def dequeue(topic: str, timeout_seconds: int = 2) -> dict[str, Any] | None:
    redis = get_redis()
    item = await redis.blpop(topic, timeout=timeout_seconds)
    if not item:
        return None
    _, raw = item
    return json.loads(raw)


async def publish_event(payload: dict[str, Any]) -> None:
    redis = get_redis()
    await redis.publish(QueueTopics.events, json.dumps(payload))
