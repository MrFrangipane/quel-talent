from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.events.application.commands.save_edition import (
    CreateEditionCommand,
    SetEditionDeletedCommand,
    SetEditionHelloAssoSlugsCommand,
    UpdateEditionCommand,
)
from app.events.application.commands.save_event import CreateEventCommand, UpdateEventCommand
from app.events.application.dto.events_dto import (
    CreateEditionRequest,
    EditionHelloAssoRequest,
    EditionResponse,
    EventRequest,
    EventResponse,
    UpdateEditionRequest,
)
from app.events.application.queries.get_editions import GetEditionQuery, GetEditionsQuery
from app.events.application.queries.get_events import GetEventsQuery
from app.events.dependencies import get_edition_repo, get_event_repo
from app.events.domain.repositories.event_repository import EditionRepository, EventRepository
from app.identity.dependencies import require_permission
from app.identity.domain.models.permission import Permission
from app.identity.domain.models.user import User

events_router = APIRouter()
editions_router = APIRouter()

_NOT_FOUND_EVENT = HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event not found")
_NOT_FOUND_EDITION = HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Edition not found")


# ── Events ────────────────────────────────────────────────
@events_router.get("/events", response_model=list[EventResponse], operation_id="get_events")
async def get_events(
    _: Annotated[User, Depends(require_permission(Permission.READ_EVENTS))],
    repo: Annotated[EventRepository, Depends(get_event_repo)],
):
    return await GetEventsQuery(repo).execute()


@events_router.post(
    "/events", response_model=EventResponse, status_code=status.HTTP_201_CREATED, operation_id="create_event"
)
async def create_event(
    body: EventRequest,
    _: Annotated[User, Depends(require_permission(Permission.CREATE_EVENTS))],
    repo: Annotated[EventRepository, Depends(get_event_repo)],
):
    return await CreateEventCommand(repo).execute(body)


@events_router.put("/events/{event_id}", response_model=EventResponse, operation_id="update_event")
async def update_event(
    event_id: int,
    body: EventRequest,
    _: Annotated[User, Depends(require_permission(Permission.CREATE_EVENTS))],
    repo: Annotated[EventRepository, Depends(get_event_repo)],
):
    result = await UpdateEventCommand(repo).execute(event_id, body)
    if result is None:
        raise _NOT_FOUND_EVENT
    return result


# ── Editions ───────────────────────────────────────────
@editions_router.get("/editions", response_model=list[EditionResponse], operation_id="get_editions")
async def get_editions(
    _: Annotated[User, Depends(require_permission(Permission.READ_EVENTS))],
    repo: Annotated[EditionRepository, Depends(get_edition_repo)],
    event_id: Annotated[int | None, Query()] = None,
    include_deleted: Annotated[bool, Query()] = False,
):
    return await GetEditionsQuery(repo).execute(event_id, include_deleted)


@editions_router.get("/editions/{edition_id}", response_model=EditionResponse, operation_id="get_edition")
async def get_edition(
    edition_id: int,
    _: Annotated[User, Depends(require_permission(Permission.READ_EVENTS))],
    repo: Annotated[EditionRepository, Depends(get_edition_repo)],
):
    result = await GetEditionQuery(repo).execute(edition_id)
    if result is None:
        raise _NOT_FOUND_EDITION
    return result


@editions_router.post(
    "/events/{event_id}/editions",
    response_model=EditionResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="create_edition",
)
async def create_edition(
    event_id: int,
    body: CreateEditionRequest,
    _: Annotated[User, Depends(require_permission(Permission.CREATE_EVENTS))],
    event_repo: Annotated[EventRepository, Depends(get_event_repo)],
    repo: Annotated[EditionRepository, Depends(get_edition_repo)],
):
    result = await CreateEditionCommand(event_repo, repo).execute(event_id, body)
    if result is None:
        raise _NOT_FOUND_EVENT
    return result


@editions_router.put("/editions/{edition_id}", response_model=EditionResponse, operation_id="update_edition")
async def update_edition(
    edition_id: int,
    body: UpdateEditionRequest,
    _: Annotated[User, Depends(require_permission(Permission.MANAGE_EDITIONS))],
    repo: Annotated[EditionRepository, Depends(get_edition_repo)],
):
    result = await UpdateEditionCommand(repo).execute(edition_id, body)
    if result is None:
        raise _NOT_FOUND_EDITION
    return result


@editions_router.put(
    "/editions/{edition_id}/helloasso",
    response_model=EditionResponse,
    operation_id="set_edition_helloasso_slugs",
)
async def set_edition_helloasso_slugs(
    edition_id: int,
    body: EditionHelloAssoRequest,
    _: Annotated[User, Depends(require_permission(Permission.MANAGE_EDITIONS))],
    repo: Annotated[EditionRepository, Depends(get_edition_repo)],
):
    result = await SetEditionHelloAssoSlugsCommand(repo).execute(edition_id, body.helloasso_slugs)
    if result is None:
        raise _NOT_FOUND_EDITION
    return result


@editions_router.post(
    "/editions/{edition_id}/mark-deleted",
    response_model=EditionResponse,
    operation_id="mark_edition_deleted",
)
async def mark_edition_deleted(
    edition_id: int,
    _: Annotated[User, Depends(require_permission(Permission.MANAGE_EDITIONS))],
    repo: Annotated[EditionRepository, Depends(get_edition_repo)],
):
    result = await SetEditionDeletedCommand(repo).execute(edition_id, deleted=True)
    if result is None:
        raise _NOT_FOUND_EDITION
    return result


@editions_router.post(
    "/editions/{edition_id}/restore",
    response_model=EditionResponse,
    operation_id="restore_edition",
)
async def restore_edition(
    edition_id: int,
    _: Annotated[User, Depends(require_permission(Permission.MANAGE_EDITIONS))],
    repo: Annotated[EditionRepository, Depends(get_edition_repo)],
):
    result = await SetEditionDeletedCommand(repo).execute(edition_id, deleted=False)
    if result is None:
        raise _NOT_FOUND_EDITION
    return result
