import uuid

from app.departments.domain.repositories.department_repository import DepartmentRepository
from app.events.domain.repositories.event_repository import EventRepository, OccurrenceRepository
from app.finance.domain.models.expense_report import Member, OccurrenceLabel
from app.finance.domain.services.finance_directory import FinanceDirectory
from app.identity.domain.repositories.user_repository import UserRepository


class ContextsFinanceDirectory(FinanceDirectory):
    """Adapter translating identity/events/departments models into finance's own vocabulary."""

    def __init__(
        self,
        user_repo: UserRepository,
        event_repo: EventRepository,
        occurrence_repo: OccurrenceRepository,
        department_repo: DepartmentRepository,
    ):
        self._user_repo = user_repo
        self._event_repo = event_repo
        self._occurrence_repo = occurrence_repo
        self._department_repo = department_repo

    async def find_member(self, user_id: uuid.UUID) -> Member | None:
        user = await self._user_repo.find_user_by_id(user_id)
        if user is None:
            return None
        return Member(id=user.id, email=user.email, name=user.name, surname=user.surname)

    async def find_occurrence_label(self, occurrence_id: int) -> OccurrenceLabel | None:
        occurrence = await self._occurrence_repo.find_occurrence_by_id(occurrence_id)
        if occurrence is None:
            return None
        event = await self._event_repo.find_event_by_id(occurrence.event_id)
        return OccurrenceLabel(
            event_id=occurrence.event_id,
            event_name=event.name if event else "",
            occurrence_name=occurrence.name,
        )

    async def department_names(self) -> dict[int, str]:
        return {d.id: d.name for d in await self._department_repo.get_all_departments()}
