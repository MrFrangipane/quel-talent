"""service accounts

Each association's own HelloAsso and Brevo accounts, and its treasurer's email. They used to be settings of
the server: they must be entered in the app.

Revision ID: 0030
Revises: 0029
Create Date: 2026-12-30 17:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0030"
down_revision: str | None = "0029"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TEXTS = (
    "treasurer_email",
    "helloasso_organization",
    "helloasso_client_id",
    "mail_from_email",
    "mail_from_name",
)


def upgrade() -> None:
    op.create_table(
        "service_accounts",
        sa.Column("association_id", sa.Integer(), autoincrement=False, nullable=False),
        *(sa.Column(name, sa.String(length=255), server_default="", nullable=False) for name in _TEXTS),
        sa.Column("helloasso_client_secret_encrypted", sa.Text(), server_default="", nullable=False),
        sa.Column("brevo_api_key_encrypted", sa.Text(), server_default="", nullable=False),
        sa.ForeignKeyConstraint(["association_id"], ["associations.id"]),
        sa.PrimaryKeyConstraint("association_id"),
    )


def downgrade() -> None:
    op.drop_table("service_accounts")
