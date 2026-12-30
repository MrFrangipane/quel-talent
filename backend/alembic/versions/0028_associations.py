"""associations

One app for several associations: roles, and being active, move from the user to their membership of an
association. What the database already holds goes to a first association, whose admins also become
superusers. An empty database gets no association: a superuser creates it in the app.

Revision ID: 0028
Revises: 0027
Create Date: 2026-12-30 16:00:00.000000
"""

import secrets
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0028"
down_revision: str | None = "0027"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

FIRST_NAME, FIRST_SLUG = "Quel Talent !", "quel-talent"

# What only exists once somebody used the app (proof states and income types come with migration 0001).
_USED = ("users", "events", "departments", "expense_types")


def upgrade() -> None:
    associations = op.create_table(
        "associations",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("slug", sa.String(length=60), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("join_secret", sa.String(length=64), nullable=False),
        sa.Column("color", sa.String(length=7), server_default="", nullable=False),
        sa.Column("logo_token", sa.String(length=64), server_default="", nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug", name="uq_associations_slug"),
        sa.UniqueConstraint("join_secret", name="uq_associations_join_secret"),
    )
    op.create_table(
        "memberships",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("association_id", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("roles", sa.JSON(), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.ForeignKeyConstraint(["association_id"], ["associations.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("user_id", "association_id"),
    )
    op.create_index("ix_memberships_association_id", "memberships", ["association_id"])
    with op.batch_alter_table("users") as batch_op:
        batch_op.add_column(
            sa.Column("is_superuser", sa.Boolean(), server_default=sa.false(), nullable=False)
        )

    connection = op.get_bind()
    if any(connection.scalar(sa.text(f"SELECT COUNT(*) FROM {table}")) for table in _USED):
        connection.execute(
            associations.insert().values(
                name=FIRST_NAME, slug=FIRST_SLUG, join_secret=secrets.token_urlsafe(32)
            )
        )
        op.execute(
            "INSERT INTO memberships (user_id, association_id, roles, is_active)"
            " SELECT u.id, a.id, u.roles, u.is_active FROM users u CROSS JOIN associations a"
        )
        users = sa.table(
            "users",
            sa.column("id", sa.Uuid),
            sa.column("roles", sa.JSON),
            sa.column("is_active", sa.Boolean),
            sa.column("is_superuser", sa.Boolean),
        )
        active = connection.execute(sa.select(users.c.id, users.c.roles).where(users.c.is_active)).all()
        for user_id, roles in active:
            if "admin" in roles:
                connection.execute(users.update().where(users.c.id == user_id).values(is_superuser=True))

    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_column("roles")
        batch_op.drop_column("is_active")


def downgrade() -> None:
    connection = op.get_bind()
    if connection.scalar(sa.text("SELECT COUNT(*) FROM associations")) > 1:
        raise RuntimeError("Several associations: going back would mix up their members")
    with op.batch_alter_table("users") as batch_op:
        batch_op.add_column(sa.Column("roles", sa.JSON(), server_default="[]", nullable=False))
        batch_op.add_column(sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False))
    op.execute(
        "UPDATE users SET roles = (SELECT m.roles FROM memberships m WHERE m.user_id = users.id),"
        " is_active = (SELECT m.is_active FROM memberships m WHERE m.user_id = users.id)"
        " WHERE id IN (SELECT user_id FROM memberships)"
    )
    with op.batch_alter_table("users") as batch_op:
        batch_op.alter_column("roles", existing_type=sa.JSON(), server_default=None)
        batch_op.drop_column("is_superuser")
    op.drop_table("memberships")
    op.drop_table("associations")
