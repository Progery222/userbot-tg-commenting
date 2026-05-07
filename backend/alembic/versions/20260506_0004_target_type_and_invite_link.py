"""Add target_type and invite_link to target_channels.

Revision ID: 20260506_0004
Revises: 20260427_0003
Create Date: 2026-05-06
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op


revision = "20260506_0004"
down_revision = "20260427_0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    target_type = sa.Enum("channel", "discussion_group", name="targettype")
    target_type.create(op.get_bind(), checkfirst=True)
    op.add_column(
        "target_channels",
        sa.Column(
            "target_type",
            target_type,
            nullable=False,
            server_default="channel",
        ),
    )
    op.add_column(
        "target_channels",
        sa.Column("invite_link", sa.String(length=255), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("target_channels", "invite_link")
    op.drop_column("target_channels", "target_type")
    sa.Enum(name="targettype").drop(op.get_bind(), checkfirst=True)
