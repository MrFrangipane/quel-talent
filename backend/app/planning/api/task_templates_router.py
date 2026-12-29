from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.identity.dependencies import require_permission
from app.identity.domain.models.permission import Permission
from app.identity.domain.models.user import User
from app.planning.application.commands.edit_task_templates import (
    DeleteTaskTemplateCommand,
    SaveTaskTemplateCommand,
)
from app.planning.application.dto.task_template_dto import TaskTemplateRequest, TaskTemplateResponse
from app.planning.application.queries.get_task_templates import GetTaskTemplatesQuery
from app.planning.dependencies import get_planning_directory, get_task_template_repo
from app.planning.domain.repositories.task_template_repository import TaskTemplateRepository
from app.planning.domain.services.planning_directory import PlanningDirectory

task_templates_router = APIRouter()

_NOT_FOUND = HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task template not found")

# Department chiefs use them too, for the tasks of their department.
Reader = Annotated[User, Depends(require_permission(Permission.READ_EVENTS))]
Manager = Annotated[User, Depends(require_permission(Permission.MANAGE_PLANNING))]
Templates = Annotated[TaskTemplateRepository, Depends(get_task_template_repo)]
Directory = Annotated[PlanningDirectory, Depends(get_planning_directory)]


@task_templates_router.get("", response_model=list[TaskTemplateResponse], operation_id="get_task_templates")
async def get_task_templates(_: Reader, templates: Templates):
    return await GetTaskTemplatesQuery(templates).execute()


@task_templates_router.post(
    "",
    response_model=TaskTemplateResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="create_task_template",
)
async def create_task_template(
    body: TaskTemplateRequest, _: Manager, templates: Templates, directory: Directory
):
    return await SaveTaskTemplateCommand(templates, directory).execute(body)


@task_templates_router.put(
    "/{template_id}", response_model=TaskTemplateResponse, operation_id="update_task_template"
)
async def update_task_template(
    template_id: int, body: TaskTemplateRequest, _: Manager, templates: Templates, directory: Directory
):
    result = await SaveTaskTemplateCommand(templates, directory).execute(body, template_id)
    if result is None:
        raise _NOT_FOUND
    return result


@task_templates_router.delete(
    "/{template_id}", status_code=status.HTTP_204_NO_CONTENT, operation_id="delete_task_template"
)
async def delete_task_template(template_id: int, _: Manager, templates: Templates) -> None:
    if not await DeleteTaskTemplateCommand(templates).execute(template_id):
        raise _NOT_FOUND
