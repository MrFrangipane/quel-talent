"""invitees

People invited to an occurrence, before (and whether or not) they buy a ticket.

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-27 14:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "invitees",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("occurrence_id", sa.Integer(), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("first_name", sa.String(length=255), server_default="", nullable=False),
        sa.Column("last_name", sa.String(length=255), server_default="", nullable=False),
        sa.Column("group_name", sa.String(length=64), server_default="", nullable=False),
        sa.Column("linked_attendee_id", sa.String(length=64), nullable=True),
        sa.Column("added_by_email", sa.String(length=255), server_default="", nullable=False),
        sa.Column("added_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["occurrence_id"], ["event_occurrences.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("occurrence_id", "email", name="uq_invitees_occurrence_email"),
    )
    op.create_index(op.f("ix_invitees_occurrence_id"), "invitees", ["occurrence_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_invitees_occurrence_id"), table_name="invitees")
    op.drop_table("invitees")
