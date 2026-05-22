"""Add scenarios.account_tags and outbound_proxies.secret.

Revision ID: 20260508_0006
Revises: 20260507_0005
Create Date: 2026-05-08
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op


revision = "20260508_0006"
down_revision = "20260507_0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "scenarios",
        sa.Column(
            "account_tags",
            sa.JSON(),
            nullable=False,
            server_default=sa.text("'[]'::json"),
        ),
    )
    op.add_column(
        "outbound_proxies",
        sa.Column("secret", sa.String(length=255), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("outbound_proxies", "secret")
    op.drop_column("scenarios", "account_tags")
