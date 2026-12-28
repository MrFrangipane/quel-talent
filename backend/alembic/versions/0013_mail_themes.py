"""mail themes

The logo and colors of an occurrence's emails. No row: the app's own look.

Revision ID: 0013
Revises: 0012
Create Date: 2026-12-28 17:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0013"
down_revision: str | None = "0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "mail_themes",
        sa.Column("occurrence_id", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("page_color", sa.String(length=7), nullable=False),
        sa.Column("content_color", sa.String(length=7), nullable=False),
        sa.Column("text_color", sa.String(length=7), nullable=False),
        sa.Column("accent_color", sa.String(length=7), nullable=False),
        sa.Column("logo_url", sa.String(length=2000), server_default="", nullable=False),
        sa.Column("wide_logo", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.ForeignKeyConstraint(["occurrence_id"], ["event_occurrences.id"]),
        sa.PrimaryKeyConstraint("occurrence_id"),
    )


def downgrade() -> None:
    op.drop_table("mail_themes")
