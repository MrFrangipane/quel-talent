"""moodboard deletions can be undone

A deleted item keeps its row for a while, so that it can be restored.

Revision ID: 0035
Revises: 0034
Create Date: 2026-12-31 10:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0035"
down_revision: str | None = "0034"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("moodboard_items") as batch_op:
        batch_op.add_column(sa.Column("deleted_at", sa.DateTime(), nullable=True))


def downgrade() -> None:
    op.execute("DELETE FROM moodboard_items WHERE deleted_at IS NOT NULL")
    with op.batch_alter_table("moodboard_items") as batch_op:
        batch_op.drop_column("deleted_at")
