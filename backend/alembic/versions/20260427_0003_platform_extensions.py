"""platform extensions: account creds, health, tags, lang_pack, semantic memory

Revision ID: 20260427_0003
Revises: 20260424_0002
Create Date: 2026-04-27
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision = "20260427_0003"
down_revision = "20260424_0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "accounts",
        sa.Column("health_checked_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column("accounts", sa.Column("telegram_api_id", sa.Integer(), nullable=True))
    op.add_column(
        "accounts",
        sa.Column("telegram_api_hash_enc", sa.LargeBinary(), nullable=True),
    )
    op.add_column("accounts", sa.Column("tags", sa.JSON(), nullable=True))
    op.add_column("accounts", sa.Column("activity_timezone", sa.String(64), nullable=True))
    op.add_column("accounts", sa.Column("sleep_window_start", sa.String(8), nullable=True))
    op.add_column("accounts", sa.Column("sleep_window_end", sa.String(8), nullable=True))
    op.add_column(
        "accounts",
        sa.Column("spam_restricted_until", sa.DateTime(timezone=True), nullable=True),
    )
    op.execute("UPDATE accounts SET tags = '[]' WHERE tags IS NULL")
    op.execute("UPDATE accounts SET activity_timezone = 'UTC' WHERE activity_timezone IS NULL")
    op.add_column("client_profiles", sa.Column("lang_pack", sa.String(64), nullable=True))
    op.create_table(
        "semantic_memory_chunks",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("account_id", UUID(as_uuid=True), sa.ForeignKey("accounts.id"), nullable=False),
        sa.Column("source", sa.String(32), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("extra", sa.JSON(), nullable=False, server_default=sa.text("'{}'")),
        sa.Column("embedding", sa.JSON(), nullable=False, server_default=sa.text("'[]'")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_semantic_memory_chunks_account_id",
        "semantic_memory_chunks",
        ["account_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_semantic_memory_chunks_account_id", table_name="semantic_memory_chunks")
    op.drop_table("semantic_memory_chunks")
    op.drop_column("client_profiles", "lang_pack")
    op.drop_column("accounts", "spam_restricted_until")
    op.drop_column("accounts", "sleep_window_end")
    op.drop_column("accounts", "sleep_window_start")
    op.drop_column("accounts", "activity_timezone")
    op.drop_column("accounts", "tags")
    op.drop_column("accounts", "telegram_api_hash_enc")
    op.drop_column("accounts", "telegram_api_id")
    op.drop_column("accounts", "health_checked_at")
