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
from app.planning.infrastructure.persistence import sqlalchemy_planning_orm  # noqa: F401
from app.shared.persistence.sqlalchemy_database import Base
from app.surveys.infrastructure.persistence import sqlalchemy_survey_orm  # noqa: F401
from app.ticketing.infrastructure.persistence import sqlalchemy_attendee_orm  # noqa: F401

# Parents first. Deleted in reverse order. `users` and `proof_states` are not replaced.
REPLACED_TABLES = (
    "departments",
    "events",
    "expense_types",
    "income_types",
    "event_occurrences",
    "department_budgets",
    "attendee_teams",
    "attendees",
    "expense_reports",
    "expense_proofs",
    "income_proofs",
    "surveys",
    "survey_responses",
)

# Emptied, never filled: they point to the occurrences the import replaces. Children first.
# `invitees` is registered by `sqlalchemy_attendee_orm`, imported above.
# `mail_templates`, `volunteers`, `task_templates` and `mission_templates` stay: they do not depend on an
# occurrence.
CLEARED_TABLES = (
    "mail_deliveries",
    "mail_campaigns",
    "invitees",
    "media_files",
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

    async def replace_all(self, rows: TargetRows) -> None:
        unknown = set(rows) - set(REPLACED_TABLES)
        if unknown:
            raise ValueError(f"Not replaceable by the legacy import: {sorted(unknown)}")
        for name in (*CLEARED_TABLES, *reversed(REPLACED_TABLES)):
            await self._session.execute(delete(self._table(name)))
        for name in REPLACED_TABLES:
            if rows.get(name):
                await self._session.execute(self._table(name).insert(), rows[name])
        if self._session.bind.dialect.name == "postgresql":
            for name in REPLACED_TABLES:
                # Rows were inserted with explicit ids: move each sequence past them.
                await self._session.execute(
                    text(
                        f"SELECT setval(pg_get_serial_sequence('{name}', 'id'), "
                        f"COALESCE((SELECT MAX(id) FROM {name}), 0) + 1, false)"
                    )
                )
        await self._session.flush()

    @staticmethod
    def _table(name: str) -> Table:
        return Base.metadata.tables[name]
