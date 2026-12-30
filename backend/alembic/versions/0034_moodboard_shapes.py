"""moodboard rectangles and texts

A moodboard also has rectangles and texts: `kind` says which columns of a row are filled.

Revision ID: 0034
Revises: 0033
Create Date: 2026-12-30 23:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0034"
down_revision: str | None = "0033"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("moodboard_items") as batch_op:
        # Until now, there were only images.
        batch_op.add_column(sa.Column("kind", sa.String(length=16), server_default="image", nullable=False))
        batch_op.add_column(sa.Column("color", sa.String(length=7), nullable=True))
        batch_op.add_column(sa.Column("text", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("text_size", sa.String(length=16), nullable=True))
        batch_op.alter_column("image_token", existing_type=sa.String(length=64), nullable=True)
    with op.batch_alter_table("moodboard_items") as batch_op:
        batch_op.alter_column("kind", existing_type=sa.String(length=16), server_default=None)


def downgrade() -> None:
    op.execute("DELETE FROM moodboard_items WHERE kind <> 'image'")
    with op.batch_alter_table("moodboard_items") as batch_op:
        batch_op.alter_column("image_token", existing_type=sa.String(length=64), nullable=False)
        for column in ("text_size", "text", "color", "kind"):
            batch_op.drop_column(column)
