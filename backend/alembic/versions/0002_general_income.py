"""income proofs without department (general income: ticket sales...)

Ticket sales used to be booked on the "Accueil" department because a department was required,
which counted them as Accueil's budget. They become general income (no department): part of the
occurrence's result, of no department's budget.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-08 22:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TICKET_DEPARTMENT = "accueil"


def upgrade() -> None:
    with op.batch_alter_table("income_proofs", schema=None) as batch_op:
        batch_op.alter_column("department_id", existing_type=sa.Integer(), nullable=True)

    op.execute(
        sa.text(
            "UPDATE income_proofs SET department_id = NULL WHERE department_id IN "
            "(SELECT id FROM departments WHERE lower(name) = :name)"
        ).bindparams(name=TICKET_DEPARTMENT)
    )


def downgrade() -> None:
    # Back to the old practice: general income booked on Accueil (when it exists).
    op.execute(
        sa.text(
            "UPDATE income_proofs SET department_id = "
            "(SELECT id FROM departments WHERE lower(name) = :name) WHERE department_id IS NULL"
        ).bindparams(name=TICKET_DEPARTMENT)
    )
    with op.batch_alter_table("income_proofs", schema=None) as batch_op:
        batch_op.alter_column("department_id", existing_type=sa.Integer(), nullable=False)
