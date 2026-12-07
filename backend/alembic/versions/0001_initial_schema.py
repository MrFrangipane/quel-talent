"""initial schema + reference data (proof states, income types)

Revision ID: 0001
Revises:
Create Date: 2026-12-07 16:00:44.491991
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:

    op.create_table(
        "departments",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("icon", sa.String(length=64), server_default="pi pi-users", nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_table(
        "events",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("emoji", sa.String(length=16), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_table(
        "expense_types",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("icon", sa.String(length=64), server_default="pi pi-tag", nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_table(
        "income_types",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("icon", sa.String(length=64), server_default="pi pi-tag", nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_table(
        "proof_states",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), server_default="", nullable=False),
        sa.Column("icon", sa.String(length=64), server_default="pi pi-circle", nullable=False),
        sa.Column("color", sa.String(length=32), server_default="secondary", nullable=False),
        sa.Column("allow_manual_assignation", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("require_comment", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("valid_for_budget", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("valid_for_report", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("mark_as_paid", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("is_default", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("idp_sub", sa.String(length=255), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("name", sa.String(length=255), server_default="", nullable=False),
        sa.Column("surname", sa.String(length=255), server_default="", nullable=False),
        sa.Column("roles", sa.JSON(), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idp_sub"),
    )
    op.create_table(
        "event_occurrences",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("event_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("helloasso_slugs", sa.JSON(), nullable=False),
        sa.Column("attendance_limit", sa.Integer(), server_default="0", nullable=False),
        sa.Column("ticket_price", sa.Float(), server_default="0", nullable=False),
        sa.Column("budget_security_margin_percent", sa.Integer(), server_default="10", nullable=False),
        sa.Column("is_deleted", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.ForeignKeyConstraint(
            ["event_id"],
            ["events.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("event_id", "name", name="uq_event_occurrences_event_name"),
    )
    with op.batch_alter_table("event_occurrences", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_event_occurrences_event_id"), ["event_id"], unique=False)

    op.create_table(
        "attendee_teams",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("occurrence_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("color", sa.String(length=32), server_default="#3b82f6", nullable=False),
        sa.ForeignKeyConstraint(
            ["occurrence_id"],
            ["event_occurrences.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("occurrence_id", "name", name="uq_attendee_teams_occurrence_name"),
    )
    with op.batch_alter_table("attendee_teams", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_attendee_teams_occurrence_id"), ["occurrence_id"], unique=False)

    op.create_table(
        "department_budgets",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("department_id", sa.Integer(), nullable=False),
        sa.Column("occurrence_id", sa.Integer(), nullable=False),
        sa.Column("allocated_budget", sa.Float(), server_default="0", nullable=False),
        sa.Column("chief_user_id", sa.Uuid(), nullable=True),
        sa.Column("deputy_chief_user_id", sa.Uuid(), nullable=True),
        sa.Column("deputy_chief_2_user_id", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(
            ["chief_user_id"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["department_id"],
            ["departments.id"],
        ),
        sa.ForeignKeyConstraint(
            ["deputy_chief_2_user_id"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["deputy_chief_user_id"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["occurrence_id"],
            ["event_occurrences.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "occurrence_id", "department_id", name="uq_department_budgets_occurrence_department"
        ),
    )
    with op.batch_alter_table("department_budgets", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_department_budgets_occurrence_id"), ["occurrence_id"], unique=False
        )

    op.create_table(
        "expense_reports",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("occurrence_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("total_amount", sa.Float(), server_default="0", nullable=False),
        sa.Column("pdf_filename", sa.String(length=512), server_default="", nullable=False),
        sa.ForeignKeyConstraint(
            ["occurrence_id"],
            ["event_occurrences.id"],
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("expense_reports", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_expense_reports_occurrence_id"), ["occurrence_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_expense_reports_user_id"), ["user_id"], unique=False)

    op.create_table(
        "income_proofs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("event_id", sa.Integer(), nullable=False),
        sa.Column("occurrence_id", sa.Integer(), nullable=False),
        sa.Column("department_id", sa.Integer(), nullable=False),
        sa.Column("income_type_id", sa.Integer(), nullable=False),
        sa.Column("amount", sa.Float(), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("is_deleted", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("upload_folder", sa.String(length=64), nullable=False),
        sa.Column("filename", sa.String(length=512), nullable=False),
        sa.Column("page_count", sa.Integer(), server_default="0", nullable=False),
        sa.ForeignKeyConstraint(
            ["department_id"],
            ["departments.id"],
        ),
        sa.ForeignKeyConstraint(
            ["event_id"],
            ["events.id"],
        ),
        sa.ForeignKeyConstraint(
            ["income_type_id"],
            ["income_types.id"],
        ),
        sa.ForeignKeyConstraint(
            ["occurrence_id"],
            ["event_occurrences.id"],
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("income_proofs", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_income_proofs_date"), ["date"], unique=False)
        batch_op.create_index(batch_op.f("ix_income_proofs_department_id"), ["department_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_income_proofs_occurrence_id"), ["occurrence_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_income_proofs_user_id"), ["user_id"], unique=False)

    op.create_table(
        "surveys",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("slug", sa.String(length=255), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("definition", sa.JSON(), nullable=False),
        sa.Column("occurrence_id", sa.Integer(), nullable=False),
        sa.Column("answers_locked", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("is_deleted", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(
            ["occurrence_id"],
            ["event_occurrences.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug"),
    )
    with op.batch_alter_table("surveys", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_surveys_occurrence_id"), ["occurrence_id"], unique=False)

    op.create_table(
        "attendees",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("attendee_id", sa.String(length=64), nullable=False),
        sa.Column("occurrence_id", sa.Integer(), nullable=False),
        sa.Column("is_staff", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("team_id", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(
            ["occurrence_id"],
            ["event_occurrences.id"],
        ),
        sa.ForeignKeyConstraint(
            ["team_id"],
            ["attendee_teams.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("attendee_id", "occurrence_id", name="uq_attendees_attendee_occurrence"),
    )
    with op.batch_alter_table("attendees", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_attendees_occurrence_id"), ["occurrence_id"], unique=False)

    op.create_table(
        "expense_proofs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("event_id", sa.Integer(), nullable=False),
        sa.Column("occurrence_id", sa.Integer(), nullable=False),
        sa.Column("department_id", sa.Integer(), nullable=False),
        sa.Column("expense_type_id", sa.Integer(), nullable=False),
        sa.Column("state_id", sa.Integer(), nullable=False),
        sa.Column("report_id", sa.Integer(), nullable=True),
        sa.Column("amount", sa.Float(), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("comment", sa.Text(), server_default="", nullable=False),
        sa.Column("is_internal", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("is_deleted", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("upload_folder", sa.String(length=64), nullable=False),
        sa.Column("filename", sa.String(length=512), nullable=False),
        sa.Column("page_count", sa.Integer(), server_default="0", nullable=False),
        sa.ForeignKeyConstraint(
            ["department_id"],
            ["departments.id"],
        ),
        sa.ForeignKeyConstraint(
            ["event_id"],
            ["events.id"],
        ),
        sa.ForeignKeyConstraint(
            ["expense_type_id"],
            ["expense_types.id"],
        ),
        sa.ForeignKeyConstraint(
            ["occurrence_id"],
            ["event_occurrences.id"],
        ),
        sa.ForeignKeyConstraint(
            ["report_id"],
            ["expense_reports.id"],
        ),
        sa.ForeignKeyConstraint(
            ["state_id"],
            ["proof_states.id"],
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("expense_proofs", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_expense_proofs_date"), ["date"], unique=False)
        batch_op.create_index(batch_op.f("ix_expense_proofs_department_id"), ["department_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_expense_proofs_occurrence_id"), ["occurrence_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_expense_proofs_user_id"), ["user_id"], unique=False)

    op.create_table(
        "survey_responses",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("survey_id", sa.Integer(), nullable=False),
        sa.Column("attendee_id", sa.String(length=64), nullable=False),
        sa.Column("answers", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(
            ["survey_id"],
            ["surveys.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("survey_id", "attendee_id", name="uq_survey_responses_survey_attendee"),
    )
    with op.batch_alter_table("survey_responses", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_survey_responses_survey_id"), ["survey_id"], unique=False)

    _seed_reference_data()


def _seed_reference_data() -> None:
    proof_states = sa.table(
        "proof_states",
        sa.column("id", sa.Integer),
        sa.column("name", sa.String),
        sa.column("description", sa.Text),
        sa.column("icon", sa.String),
        sa.column("color", sa.String),
        sa.column("allow_manual_assignation", sa.Boolean),
        sa.column("require_comment", sa.Boolean),
        sa.column("valid_for_budget", sa.Boolean),
        sa.column("valid_for_report", sa.Boolean),
        sa.column("mark_as_paid", sa.Boolean),
        sa.column("is_default", sa.Boolean),
    )
    op.bulk_insert(
        proof_states,
        [
            {
                "id": 1,
                "name": "En attente",
                "description": "Justificatif reçu, en attente de vérification",
                "icon": "pi pi-hourglass",
                "color": "warn",
                "allow_manual_assignation": True,
                "require_comment": False,
                "valid_for_budget": True,
                "valid_for_report": False,
                "mark_as_paid": False,
                "is_default": True,
            },
            {
                "id": 2,
                "name": "Validé",
                "description": "Vérifié, à rembourser dans la prochaine note de frais",
                "icon": "pi pi-check",
                "color": "info",
                "allow_manual_assignation": True,
                "require_comment": False,
                "valid_for_budget": True,
                "valid_for_report": True,
                "mark_as_paid": False,
                "is_default": False,
            },
            {
                "id": 3,
                "name": "Payé",
                "description": "Remboursé via une note de frais",
                "icon": "pi pi-wallet",
                "color": "success",
                "allow_manual_assignation": False,
                "require_comment": False,
                "valid_for_budget": True,
                "valid_for_report": True,
                "mark_as_paid": True,
                "is_default": False,
            },
            {
                "id": 4,
                "name": "Rejeté",
                "description": "Refusé par la trésorerie (voir le commentaire)",
                "icon": "pi pi-times",
                "color": "danger",
                "allow_manual_assignation": True,
                "require_comment": True,
                "valid_for_budget": False,
                "valid_for_report": False,
                "mark_as_paid": False,
                "is_default": False,
            },
        ],
    )
    income_types = sa.table("income_types", sa.column("name", sa.String), sa.column("icon", sa.String))
    op.bulk_insert(
        income_types,
        [
            {"name": "Vente", "icon": "pi pi-credit-card"},
            {"name": "Location de matériel", "icon": "pi pi-clock"},
            {"name": "Prestation de service", "icon": "pi pi-user"},
        ],
    )
    if op.get_bind().dialect.name == "postgresql":
        op.execute(
            "SELECT setval(pg_get_serial_sequence('proof_states', 'id'), (SELECT MAX(id) FROM proof_states))"
        )


def downgrade() -> None:

    with op.batch_alter_table("survey_responses", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_survey_responses_survey_id"))

    op.drop_table("survey_responses")
    with op.batch_alter_table("expense_proofs", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_expense_proofs_user_id"))
        batch_op.drop_index(batch_op.f("ix_expense_proofs_occurrence_id"))
        batch_op.drop_index(batch_op.f("ix_expense_proofs_department_id"))
        batch_op.drop_index(batch_op.f("ix_expense_proofs_date"))

    op.drop_table("expense_proofs")
    with op.batch_alter_table("attendees", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_attendees_occurrence_id"))

    op.drop_table("attendees")
    with op.batch_alter_table("surveys", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_surveys_occurrence_id"))

    op.drop_table("surveys")
    with op.batch_alter_table("income_proofs", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_income_proofs_user_id"))
        batch_op.drop_index(batch_op.f("ix_income_proofs_occurrence_id"))
        batch_op.drop_index(batch_op.f("ix_income_proofs_department_id"))
        batch_op.drop_index(batch_op.f("ix_income_proofs_date"))

    op.drop_table("income_proofs")
    with op.batch_alter_table("expense_reports", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_expense_reports_user_id"))
        batch_op.drop_index(batch_op.f("ix_expense_reports_occurrence_id"))

    op.drop_table("expense_reports")
    with op.batch_alter_table("department_budgets", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_department_budgets_occurrence_id"))

    op.drop_table("department_budgets")
    with op.batch_alter_table("attendee_teams", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_attendee_teams_occurrence_id"))

    op.drop_table("attendee_teams")
    with op.batch_alter_table("event_occurrences", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_event_occurrences_event_id"))

    op.drop_table("event_occurrences")
    op.drop_table("users")
    op.drop_table("proof_states")
    op.drop_table("income_types")
    op.drop_table("expense_types")
    op.drop_table("events")
    op.drop_table("departments")
