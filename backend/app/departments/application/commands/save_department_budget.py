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


class SaveDepartmentBudgetCommand:
    def __init__(self, department_repo: DepartmentRepository, budget_repo: DepartmentBudgetRepository):
        self._department_repo = department_repo
        self._budget_repo = budget_repo

    async def execute(
        self, occurrence_id: int, department_id: int, body: DepartmentBudgetRequest
    ) -> DepartmentBudgetResponse | None:
        if await self._department_repo.find_department_by_id(department_id) is None:
            return None
        budget = DepartmentBudget(
            department_id=department_id,
            occurrence_id=occurrence_id,
            allocated_budget=body.allocated_budget,
            chief_user_id=body.chief_user_id,
            deputy_chief_user_id=body.deputy_chief_user_id,
            deputy_chief_2_user_id=body.deputy_chief_2_user_id,
        )
        return to_budget_response(await self._budget_repo.save_budget(budget))
