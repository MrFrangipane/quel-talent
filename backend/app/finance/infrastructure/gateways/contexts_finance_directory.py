import uuid

from app.departments.domain.repositories.department_repository import DepartmentRepository
from app.events.domain.repositories.event_repository import EditionRepository, EventRepository
from app.finance.domain.models.expense_report import EditionLabel, Member
from app.finance.domain.services.finance_directory import FinanceDirectory
from app.identity.domain.repositories.user_repository import UserRepository


class ContextsFinanceDirectory(FinanceDirectory):
    """Adapter translating identity/events/departments models into finance's own vocabulary."""

    def __init__(
        self,
        user_repo: UserRepository,
        event_repo: EventRepository,
        edition_repo: EditionRepository,
        department_repo: DepartmentRepository,
    ):
        self._user_repo = user_repo
        self._event_repo = event_repo
        self._edition_repo = edition_repo
        self._department_repo = department_repo

    async def find_member(self, user_id: uuid.UUID) -> Member | None:
        user = await self._user_repo.find_user_by_id(user_id)
        if user is None:
            return None
        return Member(id=user.id, email=user.email, name=user.name, surname=user.surname)

    async def find_edition_label(self, edition_id: int) -> EditionLabel | None:
        edition = await self._edition_repo.find_edition_by_id(edition_id)
        if edition is None:
            return None
        event = await self._event_repo.find_event_by_id(edition.event_id)
        return EditionLabel(
            event_id=edition.event_id,
            event_name=event.name if event else "",
            edition_name=edition.name,
        )

    async def department_names(self) -> dict[int, str]:
        return {d.id: d.name for d in await self._department_repo.get_all_departments()}
