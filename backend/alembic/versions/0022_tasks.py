"""tasks

What is to be done for an edition, who is in charge, and before when.

Revision ID: 0022
Revises: 0021
Create Date: 2026-12-29 20:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0022"
down_revision: str | None = "0021"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "tasks",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("occurrence_id", sa.Integer(), nullable=False),
        sa.Column("department_id", sa.Integer(), nullable=True),
        sa.Column("volunteer_id", sa.Integer(), nullable=True),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("due", sa.Date(), nullable=True),
        sa.Column("note", sa.Text(), server_default="", nullable=False),
        sa.Column("done_at", sa.DateTime(), nullable=True),
        sa.Column("done_by_user_id", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"]),
        sa.ForeignKeyConstraint(["done_by_user_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["occurrence_id"], ["event_occurrences.id"]),
        sa.ForeignKeyConstraint(["volunteer_id"], ["volunteers.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_tasks_occurrence_id", "tasks", ["occurrence_id"])
    op.create_index("ix_tasks_volunteer_id", "tasks", ["volunteer_id"])


def downgrade() -> None:
    op.drop_index("ix_tasks_volunteer_id", table_name="tasks")
    op.drop_index("ix_tasks_occurrence_id", table_name="tasks")
    op.drop_table("tasks")
