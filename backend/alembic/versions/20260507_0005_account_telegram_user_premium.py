"""Add telegram_user_id and is_premium to accounts.

Revision ID: 20260507_0005
Revises: 20260506_0004
Create Date: 2026-05-07
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op


revision = "20260507_0005"
down_revision = "20260506_0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("accounts", sa.Column("telegram_user_id", sa.Integer(), nullable=True))
    op.add_column(
        "accounts",
        sa.Column("is_premium", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )


def downgrade() -> None:
    op.drop_column("accounts", "is_premium")
    op.drop_column("accounts", "telegram_user_id")
