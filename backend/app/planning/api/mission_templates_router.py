from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.identity.dependencies import require_permission
from app.identity.domain.models.permission import Permission
from app.identity.domain.models.user import User
from app.planning.application.commands.edit_mission_templates import (
    DeleteMissionTemplateCommand,
    SaveMissionTemplateCommand,
)
from app.planning.application.dto.mission_template_dto import MissionTemplateRequest, MissionTemplateResponse
from app.planning.application.queries.get_mission_templates import GetMissionTemplatesQuery
from app.planning.dependencies import get_mission_template_repo, get_planning_directory
from app.planning.domain.repositories.mission_template_repository import MissionTemplateRepository
from app.planning.domain.services.planning_directory import PlanningDirectory

mission_templates_router = APIRouter()

_NOT_FOUND = HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Mission template not found")

# Department chiefs use them too, for the tasks of their department.
Reader = Annotated[User, Depends(require_permission(Permission.READ_EVENTS))]
Manager = Annotated[User, Depends(require_permission(Permission.MANAGE_PLANNING))]
Templates = Annotated[MissionTemplateRepository, Depends(get_mission_template_repo)]
Directory = Annotated[PlanningDirectory, Depends(get_planning_directory)]


@mission_templates_router.get(
    "", response_model=list[MissionTemplateResponse], operation_id="get_mission_templates"
)
async def get_mission_templates(_: Reader, templates: Templates):
    return await GetMissionTemplatesQuery(templates).execute()


@mission_templates_router.post(
    "",
    response_model=MissionTemplateResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="create_mission_template",
)
async def create_mission_template(
    body: MissionTemplateRequest, _: Manager, templates: Templates, directory: Directory
):
    return await SaveMissionTemplateCommand(templates, directory).execute(body)


@mission_templates_router.put(
    "/{template_id}", response_model=MissionTemplateResponse, operation_id="update_mission_template"
)
async def update_mission_template(
    template_id: int, body: MissionTemplateRequest, _: Manager, templates: Templates, directory: Directory
):
    result = await SaveMissionTemplateCommand(templates, directory).execute(body, template_id)
    if result is None:
        raise _NOT_FOUND
    return result


@mission_templates_router.delete(
    "/{template_id}", status_code=status.HTTP_204_NO_CONTENT, operation_id="delete_mission_template"
)
async def delete_mission_template(template_id: int, _: Manager, templates: Templates) -> None:
    if not await DeleteMissionTemplateCommand(templates).execute(template_id):
        raise _NOT_FOUND
