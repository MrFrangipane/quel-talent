"""members on missions

Missions and tasks are given to members of the organization, no longer to volunteers who may have no account.
Volunteers without an account are deleted: they leave their missions, and their tasks have nobody in charge
anymore. The emojis and other names of the volunteers are lost too.

Going back makes a volunteer of every member who has a mission or a task.

Revision ID: 0037
Revises: 0036
Create Date: 2026-12-31 15:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0037"
down_revision: str | None = "0036"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("mission_assignments", sa.Column("user_id", sa.Uuid(), nullable=True))
    op.add_column("tasks", sa.Column("assignee_user_id", sa.Uuid(), nullable=True))
    for table, column in (("mission_assignments", "user_id"), ("tasks", "assignee_user_id")):
        op.execute(
            f"UPDATE {table} SET {column} ="
            f" (SELECT volunteers.user_id FROM volunteers WHERE volunteers.id = {table}.volunteer_id)"
        )
    op.execute("DELETE FROM mission_assignments WHERE user_id IS NULL")

    with op.batch_alter_table("mission_assignments") as batch_op:
        batch_op.drop_index("ix_mission_assignments_volunteer_id")
        batch_op.drop_constraint("uq_mission_assignments_mission_volunteer", type_="unique")
        batch_op.drop_column("volunteer_id")  # and its foreign key
        batch_op.alter_column("user_id", existing_type=sa.Uuid(), nullable=False)
        batch_op.create_foreign_key("fk_mission_assignments_user_id", "users", ["user_id"], ["id"])
        batch_op.create_unique_constraint("uq_mission_assignments_mission_user", ["mission_id", "user_id"])
        batch_op.create_index("ix_mission_assignments_user_id", ["user_id"])
    with op.batch_alter_table("tasks") as batch_op:
        batch_op.drop_index("ix_tasks_volunteer_id")
        batch_op.drop_column("volunteer_id")
        batch_op.create_foreign_key("fk_tasks_assignee_user_id", "users", ["assignee_user_id"], ["id"])
        batch_op.create_index("ix_tasks_assignee_user_id", ["assignee_user_id"])
    op.drop_table("volunteers")


def downgrade() -> None:
    op.create_table(
        "volunteers",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("emoji", sa.String(length=16), server_default="", nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=True),
        sa.Column("is_archived", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("organization_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organizations.id"], name="fk_volunteers_organization_id"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "user_id", name="uq_volunteers_organization_user"),
    )
    op.create_index("ix_volunteers_organization_id", "volunteers", ["organization_id"])
    op.execute(
        "INSERT INTO volunteers (organization_id, user_id, name)"
        " SELECT people.organization_id, users.id, SUBSTR(TRIM(users.name || ' ' || users.surname), 1, 255)"
        " FROM (SELECT organization_id, user_id FROM mission_assignments"
        " UNION SELECT organization_id, assignee_user_id FROM tasks) AS people"
        " JOIN users ON users.id = people.user_id"
    )

    op.add_column("mission_assignments", sa.Column("volunteer_id", sa.Integer(), nullable=True))
    op.add_column("tasks", sa.Column("volunteer_id", sa.Integer(), nullable=True))
    for table, column in (("mission_assignments", "user_id"), ("tasks", "assignee_user_id")):
        op.execute(
            f"UPDATE {table} SET volunteer_id = (SELECT volunteers.id FROM volunteers"
            f" WHERE volunteers.user_id = {table}.{column}"
            f" AND volunteers.organization_id = {table}.organization_id)"
        )

    with op.batch_alter_table("tasks") as batch_op:
        batch_op.drop_index("ix_tasks_assignee_user_id")
        batch_op.drop_constraint("fk_tasks_assignee_user_id", type_="foreignkey")
        batch_op.drop_column("assignee_user_id")
        batch_op.create_foreign_key("tasks_volunteer_id_fkey", "volunteers", ["volunteer_id"], ["id"])
        batch_op.create_index("ix_tasks_volunteer_id", ["volunteer_id"])
    with op.batch_alter_table("mission_assignments") as batch_op:
        batch_op.drop_index("ix_mission_assignments_user_id")
        batch_op.drop_constraint("uq_mission_assignments_mission_user", type_="unique")
        batch_op.drop_constraint("fk_mission_assignments_user_id", type_="foreignkey")
        batch_op.drop_column("user_id")
        batch_op.alter_column("volunteer_id", existing_type=sa.Integer(), nullable=False)
        batch_op.create_foreign_key(
            "mission_assignments_volunteer_id_fkey", "volunteers", ["volunteer_id"], ["id"]
        )
        batch_op.create_unique_constraint(
            "uq_mission_assignments_mission_volunteer", ["mission_id", "volunteer_id"]
        )
        batch_op.create_index("ix_mission_assignments_volunteer_id", ["volunteer_id"])
