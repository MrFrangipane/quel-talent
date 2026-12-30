from app.departments.application.dto.departments_dto import (
    DepartmentBudgetRequest,
    DepartmentBudgetResponse,
    to_budget_response,
)
from app.departments.domain.models.department import DepartmentBudget
from app.departments.domain.repositories.department_repository import (
    DepartmentBudgetRepository,
    DepartmentRepository,
)
from app.shared.domain.errors import NotFound, PermissionDenied


class SaveDepartmentBudgetCommand:
    def __init__(self, department_repo: DepartmentRepository, budget_repo: DepartmentBudgetRepository):
        self._department_repo = department_repo
        self._budget_repo = budget_repo

    async def execute(
        self, edition_id: int, department_id: int, body: DepartmentBudgetRequest, *, can_allocate: bool
    ) -> DepartmentBudgetResponse:
        """Staff may set a department's team; only accountants (and admins) may change its allocation."""
        if await self._department_repo.find_department_by_id(department_id) is None:
            raise NotFound("Department not found")
        if not can_allocate:
            stored = await self._budget_repo.find_budget(edition_id, department_id)
            if body.allocated_budget != (stored.allocated_budget if stored else 0):
                raise PermissionDenied("Seuls les comptables peuvent modifier le budget alloué")
        budget = DepartmentBudget(
            department_id=department_id,
            edition_id=edition_id,
            allocated_budget=body.allocated_budget,
            chief_user_id=body.chief_user_id,
            deputy_chief_user_id=body.deputy_chief_user_id,
            deputy_chief_2_user_id=body.deputy_chief_2_user_id,
        )
        return to_budget_response(await self._budget_repo.save_budget(budget))
