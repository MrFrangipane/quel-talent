"""mission templates

Lists of missions, with their shifts, prepared once, to be added to any edition.

Revision ID: 0024
Revises: 0023
Create Date: 2026-12-29 23:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0024"
down_revision: str | None = "0023"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "mission_templates",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "mission_template_lines",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("template_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("department_id", sa.Integer(), nullable=True),
        sa.Column("days_before", sa.Integer(), nullable=True),
        sa.Column("start_time", sa.Time(), nullable=True),
        sa.Column("end_time", sa.Time(), nullable=True),
        sa.Column("every_minutes", sa.Integer(), nullable=True),
        sa.Column("place", sa.String(length=255), server_default="", nullable=False),
        sa.Column("people_needed", sa.Integer(), nullable=True),
        sa.Column("note", sa.Text(), server_default="", nullable=False),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["template_id"], ["mission_templates.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_mission_template_lines_template_id", "mission_template_lines", ["template_id"])


def downgrade() -> None:
    op.drop_index("ix_mission_template_lines_template_id", table_name="mission_template_lines")
    op.drop_table("mission_template_lines")
    op.drop_table("mission_templates")
