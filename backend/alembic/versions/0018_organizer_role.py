"""users: organizer role

The staff role keeps only a member's own expenses and a read-only view of the events. What it loses is now
the organizer role, which can also edit the editions and read the survey answers: whoever was staff gets it,
so nobody loses access. Administrators then remove it from those who do not need it.

Revision ID: 0018
Revises: 0017
Create Date: 2026-12-28 23:30:00.000000
"""

from collections.abc import Callable, Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0018"
down_revision: str | None = "0017"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_users = sa.table("users", sa.column("id", sa.Uuid()), sa.column("roles", sa.JSON()))


def upgrade() -> None:
    _change_roles(lambda roles: roles | {"organizer"} if "staff" in roles else roles)


def downgrade() -> None:
    # Before, staff was the closest to an organizer; the invitees and mailings were for admins only.
    def old_roles(roles: set[str]) -> set[str]:
        kept = roles - {"organizer", "communication"}
        return kept | {"staff"} if "organizer" in roles else kept

    _change_roles(old_roles)


def _change_roles(change: Callable[[set[str]], set[str]]) -> None:
    connection = op.get_bind()
    for user_id, roles in connection.execute(sa.select(_users.c.id, _users.c.roles)).all():
        before = set(roles or [])
        after = change(before)
        if after != before:
            connection.execute(_users.update().where(_users.c.id == user_id).values(roles=sorted(after)))
