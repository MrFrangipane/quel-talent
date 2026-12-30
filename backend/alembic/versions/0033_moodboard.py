"""moodboard

The images on the moodboard of an edition. The files themselves are in the uploads folder.

Revision ID: 0033
Revises: 0032
Create Date: 2026-12-30 21:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0033"
down_revision: str | None = "0032"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "moodboard_items",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("edition_id", sa.Integer(), nullable=False),
        sa.Column("x", sa.Float(), nullable=False),
        sa.Column("y", sa.Float(), nullable=False),
        sa.Column("width", sa.Float(), nullable=False),
        sa.Column("height", sa.Float(), nullable=False),
        sa.Column("image_token", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("organization_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["edition_id"], ["event_editions.id"]),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("image_token", name="uq_moodboard_items_image_token"),
    )
    op.create_index("ix_moodboard_items_edition_id", "moodboard_items", ["edition_id"])
    op.create_index("ix_moodboard_items_organization_id", "moodboard_items", ["organization_id"])


def downgrade() -> None:
    op.drop_index("ix_moodboard_items_organization_id", table_name="moodboard_items")
    op.drop_index("ix_moodboard_items_edition_id", table_name="moodboard_items")
    op.drop_table("moodboard_items")
