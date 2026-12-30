"""emojis of pôles and types

Pôles, expense types and income types get an emoji, like events and volunteers, instead of a PrimeIcons icon.
Going back gives them all the default icon.

Revision ID: 0032
Revises: 0031
Create Date: 2026-12-30 19:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op
from app.shared.domain.icon_emojis import DEFAULT_DEPARTMENT_EMOJI, DEFAULT_TYPE_EMOJI, emoji_for_icon

revision: str = "0032"
down_revision: str | None = "0031"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Table → default emoji, default icon.
TABLES = {
    "departments": (DEFAULT_DEPARTMENT_EMOJI, "pi pi-users"),
    "expense_types": (DEFAULT_TYPE_EMOJI, "pi pi-tag"),
    "income_types": (DEFAULT_TYPE_EMOJI, "pi pi-tag"),
}


# Columns are added and dropped in place: a batch would rebuild the table, which others refer to.
def upgrade() -> None:
    connection = op.get_bind()
    for name, (emoji, _) in TABLES.items():
        op.add_column(name, sa.Column("emoji", sa.String(length=16), server_default=emoji, nullable=False))
        table = sa.table(name, sa.column("icon", sa.String), sa.column("emoji", sa.String))
        for icon in connection.scalars(sa.select(table.c.icon).distinct()).all():
            connection.execute(
                table.update().where(table.c.icon == icon).values(emoji=emoji_for_icon(icon, emoji))
            )
        op.drop_column(name, "icon")


def downgrade() -> None:
    for name, (_, icon) in TABLES.items():
        op.add_column(name, sa.Column("icon", sa.String(length=64), server_default=icon, nullable=False))
        op.drop_column(name, "emoji")
