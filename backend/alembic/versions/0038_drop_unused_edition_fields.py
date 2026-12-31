"""drop unused edition fields

The ticket price and the budget margin of an edition were saved but never used. Going back gives every edition
the default ones.

Revision ID: 0038
Revises: 0037
Create Date: 2026-12-31 16:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0038"
down_revision: str | None = "0037"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_column("event_editions", "budget_security_margin_percent")
    op.drop_column("event_editions", "ticket_price")


def downgrade() -> None:
    op.add_column(
        "event_editions", sa.Column("ticket_price", sa.Numeric(12, 2), server_default="0", nullable=False)
    )
    op.add_column(
        "event_editions",
        sa.Column("budget_security_margin_percent", sa.Integer(), server_default="10", nullable=False),
    )
