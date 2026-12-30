"""organizations

Associations are now called organizations, as not all of them are associations in the French sense: the
table, its key in the other ones, and the names of their indexes and constraints.

Revision ID: 0031
Revises: 0030
Create Date: 2026-12-30 18:00:00.000000
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0031"
down_revision: str | None = "0030"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Where the organization is a column of its own.
OWNED = (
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
# Where it is part of the primary key.
KEYED = ("mail_style", "memberships", "service_accounts")

# Table → what is unique within an organization, and how the constraint calls it.
UNIQUES = {
    "departments": ("name", "name"),
    "events": ("name", "name"),
    "expense_types": ("name", "name"),
    "income_types": ("name", "name"),
    "proof_states": ("name", "name"),
    "mail_templates": ("name", "name"),
    "mail_campaigns": ("client_request_id", "request"),
    "mail_suppressions": ("email", "email"),
    "media_files": ("key", "key"),
    "volunteers": ("user_id", "user"),
}


def upgrade() -> None:
    _rename("association", "organization")


def downgrade() -> None:
    _rename("organization", "association")


def _rename(old: str, new: str) -> None:
    op.rename_table(f"{old}s", f"{new}s")
    with op.batch_alter_table(f"{new}s") as batch_op:
        for column in ("slug", "join_secret"):
            batch_op.drop_constraint(f"uq_{old}s_{column}", type_="unique")
            batch_op.create_unique_constraint(f"uq_{new}s_{column}", [column])

    for table in (*OWNED, *KEYED):
        # Not a batch: it would copy the table, while both databases rename a column in place.
        op.execute(f"ALTER TABLE {table} RENAME COLUMN {old}_id TO {new}_id")

    for table in OWNED:
        with op.batch_alter_table(table) as batch_op:
            batch_op.drop_index(f"ix_{table}_{old}_id")
            batch_op.create_index(f"ix_{table}_{new}_id", [f"{new}_id"])
            batch_op.drop_constraint(f"fk_{table}_{old}_id", type_="foreignkey")
            batch_op.create_foreign_key(f"fk_{table}_{new}_id", f"{new}s", [f"{new}_id"], ["id"])
            if table in UNIQUES:
                column, called = UNIQUES[table]
                batch_op.drop_constraint(f"uq_{table}_{old}_{called}", type_="unique")
                batch_op.create_unique_constraint(f"uq_{table}_{new}_{called}", [f"{new}_id", column])

    op.drop_index(f"ix_memberships_{old}_id", "memberships")
    op.create_index(f"ix_memberships_{new}_id", "memberships", [f"{new}_id"])

    if op.get_context().dialect.name == "postgresql":
        # The names it chose itself. SQLite gave none.
        op.execute(f"ALTER SEQUENCE {old}s_id_seq RENAME TO {new}s_id_seq")
        op.execute(f"ALTER TABLE {new}s RENAME CONSTRAINT {old}s_pkey TO {new}s_pkey")
        for table in KEYED:
            op.execute(
                f"ALTER TABLE {table} RENAME CONSTRAINT {table}_{old}_id_fkey TO {table}_{new}_id_fkey"
            )
