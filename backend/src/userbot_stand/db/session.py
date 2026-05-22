from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

from userbot_stand.config import get_settings
from userbot_stand.db.base import Base
from userbot_stand.db import models  # noqa: F401


settings = get_settings()

engine: AsyncEngine = create_async_engine(settings.database_url, future=True, echo=False)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


async def get_db_session() -> AsyncIterator[AsyncSession]:
    async with SessionLocal() as session:
        yield session


async def init_db() -> None:
    from sqlalchemy import text

    is_pg = "postgresql" in settings.database_url
    async with engine.begin() as conn:
        if is_pg:
            await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        await conn.run_sync(Base.metadata.create_all, checkfirst=True)
        if is_pg:
            res = await conn.execute(
                text(
                    "SELECT udt_name FROM information_schema.columns "
                    "WHERE table_schema = 'public' AND table_name = 'semantic_memory_chunks' "
                    "AND column_name = 'embedding'"
                )
            )
            row = res.fetchone()
            if row is not None and row[0] == "vector":
                await conn.execute(
                    text(
                        "CREATE INDEX IF NOT EXISTS ix_semantic_memory_chunks_embedding_hnsw "
                        "ON semantic_memory_chunks USING hnsw (embedding vector_cosine_ops)"
                    )
                )
