from app.departments.application.dto.departments_dto import DepartmentResponse, to_department_response
from app.departments.domain.repositories.department_repository import DepartmentRepository


class GetDepartmentsQuery:
    def __init__(self, repo: DepartmentRepository):
        self._repo = repo

    async def execute(self) -> list[DepartmentResponse]:
        return [to_department_response(d) for d in await self._repo.get_all_departments()]
