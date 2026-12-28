"""team lore

What emails say about a team: a second color, a description, two images and free details (label, value).

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-28 15:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0011"
down_revision: str | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("attendee_teams") as batch:
        batch.add_column(
            sa.Column("secondary_color", sa.String(length=32), server_default="", nullable=False)
        )
        batch.add_column(sa.Column("description", sa.Text(), server_default="", nullable=False))
        batch.add_column(sa.Column("image_url", sa.String(length=2000), server_default="", nullable=False))
        batch.add_column(sa.Column("banner_url", sa.String(length=2000), server_default="", nullable=False))
        batch.add_column(sa.Column("details", sa.JSON(), server_default="[]", nullable=False))


def downgrade() -> None:
    with op.batch_alter_table("attendee_teams") as batch:
        batch.drop_column("details")
        batch.drop_column("banner_url")
        batch.drop_column("image_url")
        batch.drop_column("description")
        batch.drop_column("secondary_color")
