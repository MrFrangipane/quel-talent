import uuid

from app.departments.domain.repositories.department_repository import (
    DepartmentBudgetRepository,
    DepartmentRepository,
)
from app.events.domain.repositories.event_repository import EditionRepository
from app.identity.domain.models.permission import Permission
from app.identity.domain.repositories.user_repository import UserRepository
from app.planning.domain.services.planning_directory import Member, PlanningDirectory


class AppPlanningDirectory(PlanningDirectory):
    def __init__(
        self,
        edition_repo: EditionRepository,
        department_repo: DepartmentRepository,
        budget_repo: DepartmentBudgetRepository,
        user_repo: UserRepository,
    ):
        self._edition_repo = edition_repo
        self._department_repo = department_repo
        self._budget_repo = budget_repo
        self._user_repo = user_repo

    async def edition_exists(self, edition_id: int) -> bool:
        return await self._edition_repo.find_edition_by_id(edition_id) is not None

    async def get_edition_ids(self) -> set[int]:
        editions = await self._edition_repo.get_all_editions(None, include_deleted=False)
        return {edition.id for edition in editions}

    async def department_exists(self, department_id: int) -> bool:
        return await self._department_repo.find_department_by_id(department_id) is not None

    async def departments_led_by(self, user_id: uuid.UUID, edition_id: int) -> frozenset[int]:
        return frozenset(
            budget.department_id
            for budget in await self._budget_repo.get_all_budgets(edition_id)
            if user_id in (budget.chief_user_id, budget.deputy_chief_user_id, budget.deputy_chief_2_user_id)
        )

    async def get_members(self) -> list[Member]:
        return [
            Member(user_id=user.id, name=user.full_name)
            for user in await self._user_repo.get_all_users()
            if user.is_active and user.full_name and user.can(Permission.READ_EVENTS)
        ]

    async def get_user_names(self) -> dict[uuid.UUID, str]:
        return {user.id: user.full_name for user in await self._user_repo.get_all_users()}
