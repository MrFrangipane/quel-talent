from typing import Any

from sqlalchemy import Table, delete, select, text
from sqlalchemy.ext.asyncio import AsyncSession

# The ORM modules register their tables on Base.metadata; the import writes every context's tables.
from app.content.infrastructure.persistence import sqlalchemy_content_orm  # noqa: F401
from app.departments.infrastructure.persistence import sqlalchemy_department_orm  # noqa: F401
from app.events.infrastructure.persistence import sqlalchemy_event_orm  # noqa: F401
from app.finance.infrastructure.persistence import sqlalchemy_finance_orm  # noqa: F401
from app.finance.infrastructure.persistence.sqlalchemy_finance_orm import ProofStateORM
from app.legacy_import.domain.models.legacy_import import TargetRows
from app.legacy_import.domain.services.ports import LegacyDataStore
from app.mailing.infrastructure.persistence import sqlalchemy_mailing_orm  # noqa: F401
from app.media.infrastructure.persistence import sqlalchemy_media_orm  # noqa: F401
from app.moodboard.infrastructure.persistence import sqlalchemy_moodboard_orm  # noqa: F401
from app.planning.infrastructure.persistence import sqlalchemy_planning_orm  # noqa: F401
from app.shared.domain.errors import BusinessRuleViolation
from app.shared.persistence.organization_scope import current_organization_id, every_organization
from app.shared.persistence.sqlalchemy_database import Base
from app.surveys.infrastructure.persistence import sqlalchemy_survey_orm  # noqa: F401
from app.ticketing.infrastructure.persistence import sqlalchemy_attendee_orm  # noqa: F401

# Only the rows of the organization that receives the data.
# Parents first. Deleted in reverse order. `users` and `proof_states` are not replaced.
REPLACED_TABLES = (
    "departments",
    "events",
    "expense_types",
    "income_types",
    "event_editions",
    "department_budgets",
    "attendee_teams",
    "attendees",
    "expense_reports",
    "expense_proofs",
    "income_proofs",
    "surveys",
    "survey_responses",
)

# Emptied, never filled: they point to the editions the import replaces. Children first.
# `invitees` is registered by `sqlalchemy_attendee_orm`, imported above.
# `mail_templates`, `volunteers` and `event_templates` stay: they do not depend on an edition.
CLEARED_TABLES = (
    "mail_deliveries",
    "mail_campaigns",
    "invitees",
    "media_files",
    "moodboard_items",
    "content_fields",
    "edition_contents",
    "mission_assignments",
    "missions",
    "tasks",
)


class SqlAlchemyLegacyDataStore(LegacyDataStore):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def proof_state_ids_by_name(self) -> dict[str, int]:
        result = await self._session.execute(select(ProofStateORM.name, ProofStateORM.id))
        return {name: state_id for name, state_id in result.all()}

    async def replace_all(self, rows: TargetRows) -> set[str]:
        unknown = set(rows) - set(REPLACED_TABLES)
        if unknown:
            raise ValueError(f"Not replaceable by the legacy import: {sorted(unknown)}")
        organization_id = current_organization_id(self._session)
        # Whole tables are written, which the session's own filter does not cover: each statement says whose
        # rows it is about.
        with every_organization(self._session):
            for name in (*CLEARED_TABLES, *reversed(REPLACED_TABLES)):
                table = self._table(name)
                await self._session.execute(delete(table).where(table.c.organization_id == organization_id))
            await self._check_survey_slugs(rows.get("surveys", []))
            shifts = {name: await self._shift(name, rows[name]) for name in REPLACED_TABLES if rows.get(name)}
            for name in REPLACED_TABLES:
                if rows.get(name):
                    await self._session.execute(
                        self._table(name).insert(),
                        [
                            {**self._shifted(name, row, shifts), "organization_id": organization_id}
                            for row in rows[name]
                        ],
                    )
            if self._session.bind.dialect.name == "postgresql":
                for name in REPLACED_TABLES:
                    # Rows were inserted with explicit ids: move each sequence past them.
                    await self._session.execute(
                        text(
                            f"SELECT setval(pg_get_serial_sequence('{name}', 'id'), "
                            f"COALESCE((SELECT MAX(id) FROM {name}), 0) + 1, false)"
                        )
                    )
        return {name for name, shift in shifts.items() if shift}

    async def _check_survey_slugs(self, surveys: list[dict[str, Any]]) -> None:
        table = self._table("surveys")
        slugs = [survey["slug"] for survey in surveys]
        taken = (await self._session.scalars(select(table.c.slug).where(table.c.slug.in_(slugs)))).all()
        if taken:
            raise BusinessRuleViolation(
                f"Une autre organisation a déjà un questionnaire à l'adresse « {taken[0]} »"
            )

    async def _shift(self, name: str, rows: list[dict[str, Any]]) -> int:
        """What to add to the ids of a table so that they are free: 0 when they already are. Only the rows of
        the other organizations are left at this point."""
        ids = {row["id"] for row in rows if "id" in row}
        table = self._table(name)
        others = set((await self._session.scalars(select(table.c.id))).all())
        return max(others) if ids & others else 0

    def _shifted(self, name: str, row: dict[str, Any], shifts: dict[str, int]) -> dict[str, Any]:
        """The row with its new id, pointing to the new ids of the others."""
        moved = dict(row)
        if "id" in moved:
            moved["id"] += shifts[name]
        for foreign_key in self._table(name).foreign_keys:
            column, target = foreign_key.parent.name, foreign_key.column.table.name
            if moved.get(column) is not None and target in shifts:
                moved[column] += shifts[target]
        return moved

    @staticmethod
    def _table(name: str) -> Table:
        return Base.metadata.tables[name]
