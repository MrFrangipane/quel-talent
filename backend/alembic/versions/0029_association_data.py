"""association data

Every row belongs to an association, and names are unique within it. Existing rows go to the only
association; without one, the reference data of migration 0001 is dropped, as each association now gets its
own when it is created.

Revision ID: 0029
Revises: 0028
Create Date: 2026-12-30 16:30:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0029"
down_revision: str | None = "0028"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLES = (
    "attendee_teams",
    "attendees",
    "content_fields",
    "department_budgets",
    "departments",
    "edition_contents",
    "event_editions",
    "event_template_missions",
    "event_template_tasks",
    "event_templates",
    "events",
    "expense_proofs",
    "expense_reports",
    "expense_types",
    "income_proofs",
    "income_types",
    "invitees",
    "mail_campaigns",
    "mail_deliveries",
    "mail_suppressions",
    "mail_templates",
    "media_files",
    "mission_assignments",
    "missions",
    "proof_states",
    "survey_responses",
    "surveys",
    "tasks",
    "volunteers",
)

# Table → its unique constraint before (None: unnamed), its column, and its name now.
UNIQUES: dict[str, tuple[str | None, str, str]] = {
    "departments": (None, "name", "uq_departments_association_name"),
    "events": (None, "name", "uq_events_association_name"),
    "expense_types": (None, "name", "uq_expense_types_association_name"),
    "income_types": (None, "name", "uq_income_types_association_name"),
    "proof_states": (None, "name", "uq_proof_states_association_name"),
    "mail_templates": (None, "name", "uq_mail_templates_association_name"),
    "mail_campaigns": (None, "client_request_id", "uq_mail_campaigns_association_request"),
    "mail_suppressions": ("uq_mail_suppressions_email", "email", "uq_mail_suppressions_association_email"),
    "media_files": ("uq_media_files_key", "key", "uq_media_files_association_key"),
    "volunteers": ("uq_volunteers_user", "user_id", "uq_volunteers_association_user"),
}

_STYLE_COLUMNS = ("font", "text_size", "color", "background_color", "text_color")


def _unnamed_unique(table: str, column: str) -> str:
    """The name PostgreSQL gave it. SQLite gave none: `NAMING` names it the same when the table is read."""
    return f"{table}_{column}_key"


NAMING = {"uq": "%(table_name)s_%(column_0_name)s_key"}


def upgrade() -> None:
    connection = op.get_bind()
    association_id = connection.scalar(sa.text("SELECT id FROM associations"))
    if association_id is None:
        op.execute("DELETE FROM proof_states")
        op.execute("DELETE FROM income_types")

    for table in TABLES:
        with op.batch_alter_table(table) as batch_op:
            batch_op.add_column(sa.Column("association_id", sa.Integer(), nullable=True))
        if association_id is not None:
            op.execute(f"UPDATE {table} SET association_id = {int(association_id)}")
        with op.batch_alter_table(table, naming_convention=NAMING) as batch_op:
            batch_op.alter_column("association_id", existing_type=sa.Integer(), nullable=False)
            batch_op.create_foreign_key(
                f"fk_{table}_association_id", "associations", ["association_id"], ["id"]
            )
            batch_op.create_index(f"ix_{table}_association_id", ["association_id"])
            if table in UNIQUES:
                old, column, new = UNIQUES[table]
                batch_op.drop_constraint(old or _unnamed_unique(table, column), type_="unique")
                batch_op.create_unique_constraint(new, ["association_id", column])

    _replace_mail_style(new_key="association_id", key=association_id)


def downgrade() -> None:
    connection = op.get_bind()
    if connection.scalar(sa.text("SELECT COUNT(*) FROM associations")) > 1:
        raise RuntimeError("Several associations: going back would mix up their data")
    _replace_mail_style(new_key="id", key=1)
    for table in reversed(TABLES):
        with op.batch_alter_table(table, naming_convention=NAMING) as batch_op:
            if table in UNIQUES:
                old, column, new = UNIQUES[table]
                batch_op.drop_constraint(new, type_="unique")
                batch_op.create_unique_constraint(old or _unnamed_unique(table, column), [column])
            batch_op.drop_index(f"ix_{table}_association_id")
            batch_op.drop_constraint(f"fk_{table}_association_id", type_="foreignkey")
            batch_op.drop_column("association_id")


def _replace_mail_style(new_key: str, key: int | None) -> None:
    """One row for the whole app becomes one row per association, and back."""
    connection = op.get_bind()
    columns = ", ".join(_STYLE_COLUMNS)
    style = connection.execute(sa.text(f"SELECT {columns} FROM mail_style")).mappings().first()
    op.drop_table("mail_style")
    foreign_keys = (
        [sa.ForeignKeyConstraint([new_key], ["associations.id"])] if new_key == "association_id" else []
    )
    table = op.create_table(
        "mail_style",
        sa.Column(new_key, sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("font", sa.String(length=32), nullable=False),
        sa.Column("text_size", sa.Integer(), nullable=False),
        sa.Column("color", sa.String(length=7), nullable=False),
        sa.Column("background_color", sa.String(length=7), nullable=False),
        sa.Column("text_color", sa.String(length=7), nullable=False),
        *foreign_keys,
        sa.PrimaryKeyConstraint(new_key),
    )
    if style is not None and key is not None:
        connection.execute(table.insert().values({**style, new_key: key}))
