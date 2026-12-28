"""mjml templates

Email templates are written in MJML. The HTML ones cannot be converted: they are deleted. Campaigns already
sent keep their own copy.

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-28 15:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _rename_body(old: str, new: str) -> None:
    op.execute("UPDATE mail_campaigns SET template_id = NULL")
    op.execute("DELETE FROM mail_templates")
    with op.batch_alter_table("mail_templates") as batch:
        batch.alter_column(old, new_column_name=new, existing_type=sa.Text(), existing_nullable=False)


def upgrade() -> None:
    _rename_body("body_html", "body_mjml")


def downgrade() -> None:
    _rename_body("body_mjml", "body_html")
