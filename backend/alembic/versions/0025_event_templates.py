"""event templates

One list holds tasks and missions. Those that had the same name become one.

Revision ID: 0025
Revises: 0024
Create Date: 2026-12-29 23:30:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0025"
down_revision: str | None = "0024"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

KINDS = ("task", "mission")


def upgrade() -> None:
    _create_templates("event_templates")
    for kind in KINDS:
        _create_lines(kind, f"event_template_{kind}s", "event_templates")

    connection = op.get_bind()
    new = _table("event_templates")
    task_lists: dict[str, list[int]] = {}  # by name, those no list of missions has joined yet
    for kind in KINDS:
        old = _table(f"{kind}_templates")
        for old_id, name in connection.execute(sa.select(old.c.id, old.c.name).order_by(old.c.id)).all():
            same_name = task_lists.get(name.strip().casefold(), [])
            if kind == "mission" and same_name:
                new_id = same_name.pop(0)
            else:
                new_id = connection.execute(new.insert().values(name=name)).inserted_primary_key[0]
                if kind == "task":
                    task_lists.setdefault(name.strip().casefold(), []).append(new_id)
            _copy_lines(kind, f"{kind}_template_lines", old_id, f"event_template_{kind}s", new_id)

    for kind in KINDS:
        _drop_lines(f"{kind}_template_lines")
        op.drop_table(f"{kind}_templates")


def downgrade() -> None:
    connection = op.get_bind()
    old = _table("event_templates")
    templates = connection.execute(sa.select(old.c.id, old.c.name).order_by(old.c.id)).all()
    for kind in KINDS:
        _create_templates(f"{kind}_templates")
        _create_lines(kind, f"{kind}_template_lines", f"{kind}_templates")
        lines, new = _table(f"event_template_{kind}s"), _table(f"{kind}_templates")
        for old_id, name in templates:
            count = sa.select(sa.func.count()).select_from(lines).where(lines.c.template_id == old_id)
            if connection.execute(count).scalar_one():
                new_id = connection.execute(new.insert().values(name=name)).inserted_primary_key[0]
                _copy_lines(kind, lines.name, old_id, f"{kind}_template_lines", new_id)

    for kind in KINDS:
        _drop_lines(f"event_template_{kind}s")
    op.drop_table("event_templates")


def _create_templates(name: str) -> None:
    op.create_table(
        name,
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )


def _create_lines(kind: str, name: str, templates: str) -> None:
    only_missions = [
        sa.Column("start_time", sa.Time(), nullable=True),
        sa.Column("end_time", sa.Time(), nullable=True),
        sa.Column("every_minutes", sa.Integer(), nullable=True),
        sa.Column("place", sa.String(length=255), server_default="", nullable=False),
        sa.Column("people_needed", sa.Integer(), nullable=True),
    ]
    op.create_table(
        name,
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("template_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("department_id", sa.Integer(), nullable=True),
        sa.Column("days_before", sa.Integer(), nullable=True),
        *(only_missions if kind == "mission" else []),
        sa.Column("note", sa.Text(), server_default="", nullable=False),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["template_id"], [f"{templates}.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(f"ix_{name}_template_id", name, ["template_id"])


def _drop_lines(name: str) -> None:
    op.drop_index(f"ix_{name}_template_id", table_name=name)
    op.drop_table(name)


def _table(name: str) -> sa.Table:
    return sa.Table(name, sa.MetaData(), autoload_with=op.get_bind(), resolve_fks=False)


def _copy_lines(kind: str, source_name: str, old_id: int, target_name: str, new_id: int) -> None:
    source, target = _table(source_name), _table(target_name)
    names = ["position", "title", "department_id", "days_before", "note"]
    if kind == "mission":
        names += ["start_time", "end_time", "every_minutes", "place", "people_needed"]
    rows = sa.select(sa.literal(new_id), *(source.c[name] for name in names)).where(
        source.c.template_id == old_id
    )
    op.get_bind().execute(target.insert().from_select(["template_id", *names], rows))
