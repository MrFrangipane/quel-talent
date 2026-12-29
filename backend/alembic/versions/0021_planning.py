"""planning

Volunteers (with or without an account), the missions of an edition, and who is on them.

Revision ID: 0021
Revises: 0020
Create Date: 2026-12-29 18:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0021"
down_revision: str | None = "0020"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "volunteers",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("emoji", sa.String(length=16), server_default="", nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=True),
        sa.Column("is_archived", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", name="uq_volunteers_user"),
    )
    op.create_table(
        "missions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("occurrence_id", sa.Integer(), nullable=False),
        sa.Column("department_id", sa.Integer(), nullable=True),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("day", sa.Date(), nullable=True),
        sa.Column("start_time", sa.Time(), nullable=True),
        sa.Column("end_time", sa.Time(), nullable=True),
        sa.Column("place", sa.String(length=255), server_default="", nullable=False),
        sa.Column("people_needed", sa.Integer(), nullable=True),
        sa.Column("note", sa.Text(), server_default="", nullable=False),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"]),
        sa.ForeignKeyConstraint(["occurrence_id"], ["event_occurrences.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_missions_occurrence_id", "missions", ["occurrence_id"])
    op.create_table(
        "mission_assignments",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("mission_id", sa.Integer(), nullable=False),
        sa.Column("volunteer_id", sa.Integer(), nullable=False),
        sa.Column("note", sa.String(length=255), server_default="", nullable=False),
        sa.ForeignKeyConstraint(["mission_id"], ["missions.id"]),
        sa.ForeignKeyConstraint(["volunteer_id"], ["volunteers.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("mission_id", "volunteer_id", name="uq_mission_assignments_mission_volunteer"),
    )
    op.create_index("ix_mission_assignments_volunteer_id", "mission_assignments", ["volunteer_id"])


def downgrade() -> None:
    op.drop_index("ix_mission_assignments_volunteer_id", table_name="mission_assignments")
    op.drop_table("mission_assignments")
    op.drop_index("ix_missions_occurrence_id", table_name="missions")
    op.drop_table("missions")
    op.drop_table("volunteers")
