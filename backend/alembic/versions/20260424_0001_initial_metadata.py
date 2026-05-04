"""initial metadata

Revision ID: 20260424_0001
Revises:
Create Date: 2026-04-24 00:00:00
"""
from __future__ import annotations

from alembic import op

from userbot_stand.db.base import Base
from userbot_stand.db import models  # noqa: F401


revision = "20260424_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)


def downgrade() -> None:
    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind)
