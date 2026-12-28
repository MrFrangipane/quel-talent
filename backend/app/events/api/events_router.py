from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.events.application.commands.save_event import CreateEventCommand, UpdateEventCommand
from app.events.application.commands.save_occurrence import (
    CreateOccurrenceCommand,
    SetOccurrenceDeletedCommand,
    SetOccurrenceHelloAssoSlugsCommand,
    UpdateOccurrenceCommand,
)
from app.events.application.dto.events_dto import (
    CreateOccurrenceRequest,
    EventRequest,
    EventResponse,
    OccurrenceHelloAssoRequest,
    OccurrenceResponse,
    UpdateOccurrenceRequest,
)
from app.events.application.queries.get_events import GetEventsQuery
from app.events.application.queries.get_occurrences import GetOccurrenceQuery, GetOccurrencesQuery
from app.events.dependencies import get_event_repo, get_occurrence_repo
from app.events.domain.repositories.event_repository import EventRepository, OccurrenceRepository
from app.identity.dependencies import require_permission
from app.identity.domain.models.permission import Permission
from app.identity.domain.models.user import User

events_router = APIRouter()
occurrences_router = APIRouter()

_NOT_FOUND_EVENT = HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event not found")
_NOT_FOUND_OCCURRENCE = HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Occurrence not found")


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


# ── Occurrences ───────────────────────────────────────────
@occurrences_router.get(
    "/occurrences", response_model=list[OccurrenceResponse], operation_id="get_occurrences"
)
async def get_occurrences(
    _: Annotated[User, Depends(require_permission(Permission.READ_EVENTS))],
    repo: Annotated[OccurrenceRepository, Depends(get_occurrence_repo)],
    event_id: Annotated[int | None, Query()] = None,
    include_deleted: Annotated[bool, Query()] = False,
):
    return await GetOccurrencesQuery(repo).execute(event_id, include_deleted)


@occurrences_router.get(
    "/occurrences/{occurrence_id}", response_model=OccurrenceResponse, operation_id="get_occurrence"
)
async def get_occurrence(
    occurrence_id: int,
    _: Annotated[User, Depends(require_permission(Permission.READ_EVENTS))],
    repo: Annotated[OccurrenceRepository, Depends(get_occurrence_repo)],
):
    result = await GetOccurrenceQuery(repo).execute(occurrence_id)
    if result is None:
        raise _NOT_FOUND_OCCURRENCE
    return result


@occurrences_router.post(
    "/events/{event_id}/occurrences",
    response_model=OccurrenceResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="create_occurrence",
)
async def create_occurrence(
    event_id: int,
    body: CreateOccurrenceRequest,
    _: Annotated[User, Depends(require_permission(Permission.CREATE_EVENTS))],
    event_repo: Annotated[EventRepository, Depends(get_event_repo)],
    repo: Annotated[OccurrenceRepository, Depends(get_occurrence_repo)],
):
    result = await CreateOccurrenceCommand(event_repo, repo).execute(event_id, body)
    if result is None:
        raise _NOT_FOUND_EVENT
    return result


@occurrences_router.put(
    "/occurrences/{occurrence_id}", response_model=OccurrenceResponse, operation_id="update_occurrence"
)
async def update_occurrence(
    occurrence_id: int,
    body: UpdateOccurrenceRequest,
    _: Annotated[User, Depends(require_permission(Permission.MANAGE_EDITIONS))],
    repo: Annotated[OccurrenceRepository, Depends(get_occurrence_repo)],
):
    result = await UpdateOccurrenceCommand(repo).execute(occurrence_id, body)
    if result is None:
        raise _NOT_FOUND_OCCURRENCE
    return result


@occurrences_router.put(
    "/occurrences/{occurrence_id}/helloasso",
    response_model=OccurrenceResponse,
    operation_id="set_occurrence_helloasso_slugs",
)
async def set_occurrence_helloasso_slugs(
    occurrence_id: int,
    body: OccurrenceHelloAssoRequest,
    _: Annotated[User, Depends(require_permission(Permission.MANAGE_EDITIONS))],
    repo: Annotated[OccurrenceRepository, Depends(get_occurrence_repo)],
):
    result = await SetOccurrenceHelloAssoSlugsCommand(repo).execute(occurrence_id, body.helloasso_slugs)
    if result is None:
        raise _NOT_FOUND_OCCURRENCE
    return result


@occurrences_router.post(
    "/occurrences/{occurrence_id}/mark-deleted",
    response_model=OccurrenceResponse,
    operation_id="mark_occurrence_deleted",
)
async def mark_occurrence_deleted(
    occurrence_id: int,
    _: Annotated[User, Depends(require_permission(Permission.MANAGE_EDITIONS))],
    repo: Annotated[OccurrenceRepository, Depends(get_occurrence_repo)],
):
    result = await SetOccurrenceDeletedCommand(repo).execute(occurrence_id, deleted=True)
    if result is None:
        raise _NOT_FOUND_OCCURRENCE
    return result


@occurrences_router.post(
    "/occurrences/{occurrence_id}/restore",
    response_model=OccurrenceResponse,
    operation_id="restore_occurrence",
)
async def restore_occurrence(
    occurrence_id: int,
    _: Annotated[User, Depends(require_permission(Permission.MANAGE_EDITIONS))],
    repo: Annotated[OccurrenceRepository, Depends(get_occurrence_repo)],
):
    result = await SetOccurrenceDeletedCommand(repo).execute(occurrence_id, deleted=False)
    if result is None:
        raise _NOT_FOUND_OCCURRENCE
    return result
