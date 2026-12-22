"""exact amounts: Float → Numeric(12, 2)

Amounts were stored as floating point numbers, which cannot hold most cents exactly. They are rounded
to the cent, which is what the app already showed.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-22 22:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# table, column, server default
AMOUNTS = (
    ("event_occurrences", "ticket_price", "0"),
    ("department_budgets", "allocated_budget", "0"),
    ("expense_reports", "total_amount", "0"),
    ("expense_proofs", "amount", None),
    ("income_proofs", "amount", None),
)


def _change_type(old: sa.types.TypeEngine, new: sa.types.TypeEngine) -> None:
    for table, column, default in AMOUNTS:
        with op.batch_alter_table(table, schema=None) as batch_op:
            batch_op.alter_column(
                column,
                existing_type=old,
                type_=new,
                existing_nullable=False,
                existing_server_default=default,
            )


def upgrade() -> None:
    _change_type(sa.Float(), sa.Numeric(12, 2))
    if op.get_bind().dialect.name == "sqlite":  # does not round to the type's scale by itself
        for table, column, _ in AMOUNTS:
            op.execute(sa.text(f"UPDATE {table} SET {column} = ROUND({column}, 2)"))


def downgrade() -> None:
    _change_type(sa.Numeric(12, 2), sa.Float())
