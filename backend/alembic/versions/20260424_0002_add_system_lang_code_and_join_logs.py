"""add system_lang_code and account_join_logs

Revision ID: 20260424_0002
Revises: 20260424_0001
Create Date: 2026-04-24 14:00:00
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID


revision = "20260424_0002"
down_revision = "20260424_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "client_profiles",
        sa.Column("system_lang_code", sa.String(length=10), nullable=True),
    )
    op.create_table(
        "account_join_logs",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, default=sa.text("gen_random_uuid()")),
        sa.Column("account_id", UUID(as_uuid=True), sa.ForeignKey("accounts.id"), nullable=False),
        sa.Column("telegram_chat_id", sa.String(length=64), nullable=False),
        sa.Column("chat_title", sa.String(length=255), nullable=True),
        sa.Column("join_type", sa.String(length=32), nullable=False, default="public"),
        sa.Column("joined_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("account_id", "telegram_chat_id", name="uq_account_join_logs_account_chat"),
    )


def downgrade() -> None:
    op.drop_table("account_join_logs")
    op.drop_column("client_profiles", "system_lang_code")
