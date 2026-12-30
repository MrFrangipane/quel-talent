"""edition mail name

The name of an edition's content becomes what emails call it when that is not its own name. The copies of
its own name are emptied, so that emails follow when the edition is renamed.

Revision ID: 0027
Revises: 0026
Create Date: 2026-12-30 14:00:00.000000
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0027"
down_revision: str | None = "0026"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_OWN_NAME = (
    "(SELECT SUBSTR(e.name || ' ' || o.name, 1, 255) FROM event_editions o JOIN events e ON e.id = o.event_id"
    " WHERE o.id = edition_contents.edition_id)"
)


def upgrade() -> None:
    op.execute(f"UPDATE edition_contents SET name = '' WHERE name = {_OWN_NAME}")


def downgrade() -> None:
    op.execute(f"UPDATE edition_contents SET name = {_OWN_NAME} WHERE name = ''")
