"""proof states: editable_by_owner

Owners may edit (or delete) their expense proofs only in the states that allow it. Existing states
not yet cleared for an expense report (pending, rejected) allow it; validated and paid ones do not.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-21 14:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("proof_states", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("editable_by_owner", sa.Boolean(), server_default=sa.false(), nullable=False)
        )
    op.execute(
        sa.text(
            "UPDATE proof_states SET editable_by_owner = :yes "
            "WHERE is_default OR (NOT valid_for_report AND NOT mark_as_paid)"
        ).bindparams(yes=True)
    )


def downgrade() -> None:
    with op.batch_alter_table("proof_states", schema=None) as batch_op:
        batch_op.drop_column("editable_by_owner")
