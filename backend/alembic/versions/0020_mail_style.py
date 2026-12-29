"""mail style

The font and colors of every email. No row: the app's own.

Revision ID: 0020
Revises: 0019
Create Date: 2026-12-29 14:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0020"
down_revision: str | None = "0019"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "mail_style",
        sa.Column("id", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("font", sa.String(length=32), nullable=False),
        sa.Column("text_size", sa.Integer(), nullable=False),
        sa.Column("color", sa.String(length=7), nullable=False),
        sa.Column("background_color", sa.String(length=7), nullable=False),
        sa.Column("text_color", sa.String(length=7), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("mail_style")
