"""media files: key

What templates call a file (`{{ media.plan }}`). The files already there get one from their name.

Revision ID: 0019
Revises: 0018
Create Date: 2026-12-29 10:00:00.000000
"""

import re
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0019"
down_revision: str | None = "0018"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_files = sa.table("media_files", sa.column("id"), sa.column("filename"), sa.column("key"))


def upgrade() -> None:
    op.add_column("media_files", sa.Column("key", sa.String(length=100), nullable=True))
    connection = op.get_bind()
    used: set[str] = set()
    for file_id, filename in connection.execute(sa.select(_files.c.id, _files.c.filename)).all():
        key = re.sub(r"[^a-z0-9]+", "_", filename.rpartition(".")[0].lower()).strip("_")
        if not key[:1].isalpha() or key in used:
            key = f"fichier_{file_id}"
        used.add(key)
        connection.execute(_files.update().where(_files.c.id == file_id).values(key=key))
    with op.batch_alter_table("media_files") as batch:
        batch.alter_column("key", existing_type=sa.String(length=100), nullable=False)
        batch.create_unique_constraint("uq_media_files_key", ["key"])


def downgrade() -> None:
    with op.batch_alter_table("media_files") as batch:
        batch.drop_constraint("uq_media_files_key", type_="unique")
        batch.drop_column("key")
