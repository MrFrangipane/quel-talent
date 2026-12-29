"""task templates

Lists of tasks prepared once, to be added to any edition.

Revision ID: 0023
Revises: 0022
Create Date: 2026-12-29 22:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0023"
down_revision: str | None = "0022"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "task_templates",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "task_template_lines",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("template_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("department_id", sa.Integer(), nullable=True),
        sa.Column("days_before", sa.Integer(), nullable=True),
        sa.Column("note", sa.Text(), server_default="", nullable=False),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["template_id"], ["task_templates.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_task_template_lines_template_id", "task_template_lines", ["template_id"])


def downgrade() -> None:
    op.drop_index("ix_task_template_lines_template_id", table_name="task_template_lines")
    op.drop_table("task_template_lines")
    op.drop_table("task_templates")
