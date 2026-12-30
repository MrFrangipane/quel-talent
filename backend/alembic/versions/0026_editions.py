"""editions

"Occurrence" becomes "edition", as everywhere else in the app. Only names change, no data.

Revision ID: 0026
Revises: 0025
Create Date: 2026-12-30 11:00:00.000000
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0026"
down_revision: str | None = "0025"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD, NEW = "occurrence", "edition"

# Every table with an `occurrence_id`, and whether that column has an index (it is the key of the others).
TABLES = {
    "attendee_teams": True,
    "attendees": True,
    "content_fields": True,
    "department_budgets": True,
    "edition_contents": False,
    "expense_proofs": True,
    "expense_reports": True,
    "income_proofs": True,
    "invitees": True,
    "mail_campaigns": True,
    "media_files": True,
    "missions": True,
    "surveys": True,
    "tasks": True,
}

# Table, name and columns, `{}` being the old or the new word.
UNIQUES = (
    ("event_{}s", "uq_event_{}s_event_name", ("event_id", "name")),
    ("attendee_teams", "uq_attendee_teams_{}_name", ("{}_id", "name")),
    ("attendees", "uq_attendees_attendee_{}", ("attendee_id", "{}_id")),
    ("content_fields", "uq_content_fields_{}_scope_key", ("{}_id", "scope", "key")),
    ("department_budgets", "uq_department_budgets_{}_department", ("{}_id", "department_id")),
    ("invitees", "uq_invitees_{}_email", ("{}_id", "email")),
)


def upgrade() -> None:
    _rename(OLD, NEW)


def downgrade() -> None:
    _rename(NEW, OLD)


def _rename(old: str, new: str) -> None:
    op.drop_index(f"ix_event_{old}s_event_id", table_name=f"event_{old}s")
    op.rename_table(f"event_{old}s", f"event_{new}s")
    op.create_index(f"ix_event_{new}s_event_id", f"event_{new}s", ["event_id"])

    for table, indexed in TABLES.items():
        if indexed:
            op.drop_index(f"ix_{table}_{old}_id", table_name=table)
        # Same on SQLite and PostgreSQL, and foreign keys and unique constraints follow.
        op.execute(f"ALTER TABLE {table} RENAME COLUMN {old}_id TO {new}_id")
        if indexed:
            op.create_index(f"ix_{table}_{new}_id", table, [f"{new}_id"])

    for table, name, columns in UNIQUES:
        with op.batch_alter_table(table.format(new)) as batch_op:
            batch_op.drop_constraint(name.format(old), type_="unique")
            batch_op.create_unique_constraint(name.format(new), [c.format(new) for c in columns])
