from __future__ import annotations

from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from userbot_stand.config import get_settings
from userbot_stand.db.base import Base
from userbot_stand.db import models  # noqa: F401


config = context.config
settings = get_settings()
_db_url = settings.database_url
if "+asyncpg" in _db_url:
    _sync_url = _db_url.replace("+asyncpg", "+psycopg", 1)
elif "+aiosqlite" in _db_url:
    _sync_url = _db_url.replace("+aiosqlite", "", 1)
else:
    _sync_url = _db_url
config.set_main_option("sqlalchemy.url", _sync_url)

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(url=url, target_metadata=target_metadata, literal_binds=True, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()

