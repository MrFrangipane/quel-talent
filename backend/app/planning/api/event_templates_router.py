from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.identity.dependencies import require_permission
from app.identity.domain.models.permission import Permission
from app.identity.domain.models.user import User
from app.planning.application.commands.edit_event_templates import (
    DeleteEventTemplateCommand,
    SaveEventTemplateCommand,
)
from app.planning.application.dto.event_template_dto import EventTemplateRequest, EventTemplateResponse
from app.planning.application.queries.get_event_templates import GetEventTemplatesQuery
from app.planning.dependencies import get_event_template_repo, get_planning_directory
from app.planning.domain.repositories.event_template_repository import EventTemplateRepository
from app.planning.domain.services.planning_directory import PlanningDirectory

event_templates_router = APIRouter()

_NOT_FOUND = HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event template not found")

# Department chiefs use them too, for what concerns their department.
Reader = Annotated[User, Depends(require_permission(Permission.READ_EVENTS))]
Manager = Annotated[User, Depends(require_permission(Permission.MANAGE_PLANNING))]
Templates = Annotated[EventTemplateRepository, Depends(get_event_template_repo)]
Directory = Annotated[PlanningDirectory, Depends(get_planning_directory)]


@event_templates_router.get(
    "", response_model=list[EventTemplateResponse], operation_id="get_event_templates"
)
async def get_event_templates(_: Reader, templates: Templates):
    return await GetEventTemplatesQuery(templates).execute()


@event_templates_router.post(
    "",
    response_model=EventTemplateResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="create_event_template",
)
async def create_event_template(
    body: EventTemplateRequest, _: Manager, templates: Templates, directory: Directory
):
    return await SaveEventTemplateCommand(templates, directory).execute(body)


@event_templates_router.put(
    "/{template_id}", response_model=EventTemplateResponse, operation_id="update_event_template"
)
async def update_event_template(
    template_id: int, body: EventTemplateRequest, _: Manager, templates: Templates, directory: Directory
):
    result = await SaveEventTemplateCommand(templates, directory).execute(body, template_id)
    if result is None:
        raise _NOT_FOUND
    return result


@event_templates_router.delete(
    "/{template_id}", status_code=status.HTTP_204_NO_CONTENT, operation_id="delete_event_template"
)
async def delete_event_template(template_id: int, _: Manager, templates: Templates) -> None:
    if not await DeleteEventTemplateCommand(templates).execute(template_id):
        raise _NOT_FOUND
