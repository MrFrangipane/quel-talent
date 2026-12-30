from app.departments.application.dto.departments_dto import DepartmentBudgetResponse, to_budget_response
from app.departments.domain.models.department import DepartmentBudget
from app.departments.domain.repositories.department_repository import (
    DepartmentBudgetRepository,
    DepartmentRepository,
)


class GetDepartmentBudgetsQuery:
    """One budget per department for the edition; departments without stored budget get a zero one."""

    def __init__(self, department_repo: DepartmentRepository, budget_repo: DepartmentBudgetRepository):
        self._department_repo = department_repo
        self._budget_repo = budget_repo

    async def execute(self, edition_id: int) -> list[DepartmentBudgetResponse]:
        stored = {b.department_id: b for b in await self._budget_repo.get_all_budgets(edition_id)}
        return [
            to_budget_response(
                stored.get(d.id) or DepartmentBudget(department_id=d.id, edition_id=edition_id)
            )
            for d in await self._department_repo.get_all_departments()
        ]
