"""expense proofs: reviewer

Who gave an expense proof its current state, and when. Unknown for the reviews made before.

Revision ID: 0017
Revises: 0016
Create Date: 2026-12-28 23:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0017"
down_revision: str | None = "0016"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_FOREIGN_KEY = "fk_expense_proofs_reviewed_by_user_id_users"


def upgrade() -> None:
    with op.batch_alter_table("expense_proofs") as batch:
        batch.add_column(sa.Column("reviewed_by_user_id", sa.Uuid(), nullable=True))
        batch.add_column(sa.Column("reviewed_at", sa.DateTime(), nullable=True))
        batch.create_foreign_key(_FOREIGN_KEY, "users", ["reviewed_by_user_id"], ["id"])


def downgrade() -> None:
    with op.batch_alter_table("expense_proofs") as batch:
        batch.drop_constraint(_FOREIGN_KEY, type_="foreignkey")
        batch.drop_column("reviewed_at")
        batch.drop_column("reviewed_by_user_id")
