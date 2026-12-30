from app.departments.application.dto.departments_dto import (
    DepartmentRequest,
    DepartmentResponse,
    to_department_response,
)
from app.departments.domain.models.department import Department
from app.departments.domain.repositories.department_repository import DepartmentRepository
from app.shared.domain.errors import AlreadyExists, NotFound


class CreateDepartmentCommand:
    def __init__(self, repo: DepartmentRepository):
        self._repo = repo

    async def execute(self, body: DepartmentRequest) -> DepartmentResponse:
        if await self._repo.find_department_by_name(body.name.strip()):
            raise AlreadyExists("Un pôle porte déjà ce nom")
        return to_department_response(
            await self._repo.save_department(Department(name=body.name.strip(), emoji=body.emoji))
        )


class UpdateDepartmentCommand:
    def __init__(self, repo: DepartmentRepository):
        self._repo = repo

    async def execute(self, department_id: int, body: DepartmentRequest) -> DepartmentResponse:
        department = await self._repo.find_department_by_id(department_id)
        if department is None:
            raise NotFound("Department not found")
        homonym = await self._repo.find_department_by_name(body.name.strip())
        if homonym and homonym.id != department_id:
            raise AlreadyExists("Un pôle porte déjà ce nom")
        department.name = body.name.strip()
        department.emoji = body.emoji
        return to_department_response(await self._repo.save_department(department))
