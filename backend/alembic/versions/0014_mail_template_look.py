"""mail template look

The banner and colors of a template, written with `{{ variables }}`. Empty: the theme of the edition.

Revision ID: 0014
Revises: 0013
Create Date: 2026-12-28 19:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0014"
down_revision: str | None = "0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("mail_templates") as batch:
        batch.add_column(sa.Column("look", sa.JSON(), server_default="{}", nullable=False))


def downgrade() -> None:
    with op.batch_alter_table("mail_templates") as batch:
        batch.drop_column("look")
