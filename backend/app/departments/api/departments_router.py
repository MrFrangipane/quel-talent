from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.departments.application.commands.save_department import (
    CreateDepartmentCommand,
    UpdateDepartmentCommand,
)
from app.departments.application.commands.save_department_budget import SaveDepartmentBudgetCommand
from app.departments.application.dto.departments_dto import (
    DepartmentBudgetRequest,
    DepartmentBudgetResponse,
    DepartmentRequest,
    DepartmentResponse,
)
from app.departments.application.queries.get_department_budgets import GetDepartmentBudgetsQuery
from app.departments.application.queries.get_departments import GetDepartmentsQuery
from app.departments.dependencies import get_department_budget_repo, get_department_repo
from app.departments.domain.repositories.department_repository import (
    DepartmentBudgetRepository,
    DepartmentRepository,
)
from app.identity.dependencies import require_permission
from app.identity.domain.models.permission import Permission
from app.identity.domain.models.user import User

departments_router = APIRouter()
department_budgets_router = APIRouter()

_NOT_FOUND = HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found")


# ── Departments ───────────────────────────────────────────
@departments_router.get(
    "/departments", response_model=list[DepartmentResponse], operation_id="get_departments"
)
async def get_departments(
    _: Annotated[User, Depends(require_permission(Permission.READ_EVENTS))],
    repo: Annotated[DepartmentRepository, Depends(get_department_repo)],
):
    return await GetDepartmentsQuery(repo).execute()


@departments_router.post(
    "/departments",
    response_model=DepartmentResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="create_department",
)
async def create_department(
    body: DepartmentRequest,
    _: Annotated[User, Depends(require_permission(Permission.MANAGE_CONFIGURATION))],
    repo: Annotated[DepartmentRepository, Depends(get_department_repo)],
):
    return await CreateDepartmentCommand(repo).execute(body)


@departments_router.put(
    "/departments/{department_id}", response_model=DepartmentResponse, operation_id="update_department"
)
async def update_department(
    department_id: int,
    body: DepartmentRequest,
    _: Annotated[User, Depends(require_permission(Permission.MANAGE_CONFIGURATION))],
    repo: Annotated[DepartmentRepository, Depends(get_department_repo)],
):
    result = await UpdateDepartmentCommand(repo).execute(department_id, body)
    if result is None:
        raise _NOT_FOUND
    return result


# ── Budgets per occurrence ────────────────────────────────
@department_budgets_router.get(
    "/occurrences/{occurrence_id}/department-budgets",
    response_model=list[DepartmentBudgetResponse],
    operation_id="get_department_budgets",
)
async def get_department_budgets(
    occurrence_id: int,
    _: Annotated[User, Depends(require_permission(Permission.READ_BUDGETS))],
    department_repo: Annotated[DepartmentRepository, Depends(get_department_repo)],
    budget_repo: Annotated[DepartmentBudgetRepository, Depends(get_department_budget_repo)],
):
    return await GetDepartmentBudgetsQuery(department_repo, budget_repo).execute(occurrence_id)


@department_budgets_router.put(
    "/occurrences/{occurrence_id}/department-budgets/{department_id}",
    response_model=DepartmentBudgetResponse,
    operation_id="save_department_budget",
)
async def save_department_budget(
    occurrence_id: int,
    department_id: int,
    body: DepartmentBudgetRequest,
    current_user: Annotated[User, Depends(require_permission(Permission.ASSIGN_CHIEFS))],
    department_repo: Annotated[DepartmentRepository, Depends(get_department_repo)],
    budget_repo: Annotated[DepartmentBudgetRepository, Depends(get_department_budget_repo)],
):
    result = await SaveDepartmentBudgetCommand(department_repo, budget_repo).execute(
        occurrence_id, department_id, body, can_allocate=current_user.can(Permission.ALLOCATE_BUDGETS)
    )
    if result is None:
        raise _NOT_FOUND
    return result
