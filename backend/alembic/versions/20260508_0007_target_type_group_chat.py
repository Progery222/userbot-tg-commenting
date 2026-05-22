"""Add group_chat to targettype enum.

Revision ID: 20260508_0007
Revises: 20260508_0006
Create Date: 2026-05-08
"""

from __future__ import annotations

from alembic import op


revision = "20260508_0007"
down_revision = "20260508_0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # PostgreSQL 9.1+; IF NOT EXISTS — PG 15+
    op.execute("ALTER TYPE targettype ADD VALUE IF NOT EXISTS 'group_chat'")


def downgrade() -> None:
    # Enum values cannot be removed safely in PostgreSQL without recreating the type.
    pass
