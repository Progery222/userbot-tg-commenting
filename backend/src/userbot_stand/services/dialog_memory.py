"""Short-term dialog buffer in Redis and long-term semantic chunk rows."""

from __future__ import annotations

import json
import logging
import uuid
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from userbot_stand.config import get_settings
from userbot_stand.db.models import SemanticMemoryChunk, SystemEventType, utcnow
from userbot_stand.services import queue
from userbot_stand.services.control_plane import log_event

logger = logging.getLogger(__name__)


def _redis_key(account_id: UUID) -> str:
    return f"dialog:buffer:{account_id}"


async def append_redis_message(
    account_id: UUID, role: str, text: str, meta: dict[str, Any] | None = None
) -> None:
    """Append a message to the sliding window in Redis (short-term memory)."""
    settings = get_settings()
    r = queue.get_redis()
    key = _redis_key(account_id)
    payload = json.dumps(
        {"role": role, "text": text, "ts": utcnow().isoformat(), "meta": meta or {}}
    )
    await r.rpush(key, payload)
    await r.ltrim(key, -settings.dialog_memory_max_messages, -1)


async def load_redis_buffer(account_id: UUID) -> list[dict[str, Any]]:
    r = queue.get_redis()
    raw = await r.lrange(_redis_key(account_id), 0, -1)
    out: list[dict[str, Any]] = []
    for item in raw:
        try:
            out.append(json.loads(item))
        except json.JSONDecodeError:
            continue
    return out


async def ingest_semantic_chunk(
    session: AsyncSession,
    *,
    account_id: UUID,
    text: str,
    embedding: list[float],
    source: str = "dialog",
    extra: dict[str, Any] | None = None,
) -> SemanticMemoryChunk:
    """Persist a long-term memory row (embedding as JSON array; upgrade to pgvector later)."""
    chunk = SemanticMemoryChunk(
        id=uuid.uuid4(),
        account_id=account_id,
        source=source,
        text=text,
        extra=extra or {},
        embedding=list(embedding),
    )
    session.add(chunk)
    await log_event(
        session,
        event_type=SystemEventType.memory_ingested,
        message="Semantic chunk stored",
        entity_type="account",
        entity_id=str(account_id),
        payload={"chunk_id": str(chunk.id), "source": source},
    )
    await session.commit()
    await session.refresh(chunk)
    return chunk


async def retrieve_relevant(
    session: AsyncSession,
    *,
    account_id: UUID,
    query_embedding: list[float],
    k: int = 5,
) -> list[SemanticMemoryChunk]:
    """Find top-k semantically similar chunks for an account by cosine distance."""
    if not query_embedding:
        return []
    stmt = (
        select(SemanticMemoryChunk)
        .where(
            SemanticMemoryChunk.account_id == account_id,
            SemanticMemoryChunk.embedding.is_not(None),
        )
        .order_by(SemanticMemoryChunk.embedding.cosine_distance(query_embedding))
        .limit(k)
    )
    result = await session.execute(stmt)
    return list(result.scalars().all())
