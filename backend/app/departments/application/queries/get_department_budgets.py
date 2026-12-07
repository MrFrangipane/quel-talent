from app.departments.application.dto.departments_dto import DepartmentBudgetResponse, to_budget_response
from app.departments.domain.models.department import DepartmentBudget
from app.departments.domain.repositories.department_repository import (
    DepartmentBudgetRepository,
    DepartmentRepository,
)


class GetDepartmentBudgetsQuery:
    """One budget per department for the occurrence; departments without stored budget get a zero one."""

    def __init__(self, department_repo: DepartmentRepository, budget_repo: DepartmentBudgetRepository):
        self._department_repo = department_repo
        self._budget_repo = budget_repo

    async def execute(self, occurrence_id: int) -> list[DepartmentBudgetResponse]:
        stored = {b.department_id: b for b in await self._budget_repo.get_all_budgets(occurrence_id)}
        return [
            to_budget_response(
                stored.get(d.id) or DepartmentBudget(department_id=d.id, occurrence_id=occurrence_id)
            )
            for d in await self._department_repo.get_all_departments()
        ]
