from datetime import date
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse

from app.content.dependencies import get_content_repo
from app.content.domain.repositories.content_repository import ContentRepository
from app.identity.dependencies import require_permission
from app.identity.domain.models.permission import Permission
from app.identity.domain.models.user import User
from app.shared.dependencies import get_ticketing_catalog
from app.shared.domain.services.ticketing_catalog import TicketingCatalog
from app.ticketing.application.commands.assign_attendees import (
    AssignRandomTeamsCommand,
    UpdateAttendeeCommand,
    UpdateAttendeesCommand,
)
from app.ticketing.application.commands.manage_invitees import (
    DeleteInviteeCommand,
    DeleteInviteesCommand,
    DeleteOccurrenceInviteesCommand,
    ImportInviteesCommand,
    InviteHoldersCommand,
    JoinWaitlistCommand,
    LeaveWaitlistCommand,
    LinkInviteeCommand,
    MarkOfferedCommand,
    SetDeclinedCommand,
    SetGroupCommand,
    SetNotHoldersCommand,
    UpdateInviteeCommand,
)
from app.ticketing.application.commands.save_team import (
    CreateTeamCommand,
    DeleteTeamCommand,
    UpdateTeamCommand,
)
from app.ticketing.application.dto.ticketing_dto import (
    AttendeeAssignmentRequest,
    AttendeeResponse,
    BulkAssignmentRequest,
    InviteeIdsRequest,
    InviteeImportRequest,
    InviteeImportResponse,
    InviteeLinkRequest,
    InviteeNotHoldersRequest,
    InviteeResponse,
    InviteesChangedResponse,
    InviteesDeclinedRequest,
    InviteesDeletedResponse,
    InviteesGroupRequest,
    InviteesResponse,
    InviteeUpdateRequest,
    InviteHoldersRequest,
    InviteHoldersResponse,
    OptionSalesResponse,
    TeamRequest,
    TeamResponse,
    TicketedEventResponse,
    TicketSalesResponse,
)
from app.ticketing.application.queries.get_attendees import ExportAttendeesCsvQuery, GetAttendeesQuery
from app.ticketing.application.queries.get_invitees import GetInviteesQuery
from app.ticketing.application.queries.get_sales import (
    GetOptionSalesQuery,
    GetTicketedEventsQuery,
    GetTicketSalesQuery,
)
from app.ticketing.application.queries.get_teams import GetTeamsQuery
from app.ticketing.dependencies import (
    get_attendee_assignment_repo,
    get_invitee_repo,
    get_occurrence_directory,
    get_team_repo,
)
from app.ticketing.domain.repositories.attendee_repository import AttendeeAssignmentRepository, TeamRepository
from app.ticketing.domain.repositories.invitee_repository import InviteeRepository
from app.ticketing.domain.services.occurrence_directory import OccurrenceDirectory

attendees_router = APIRouter()
teams_router = APIRouter()
helloasso_router = APIRouter()
invitees_router = APIRouter()

Directory = Annotated[OccurrenceDirectory, Depends(get_occurrence_directory)]
Catalog = Annotated[TicketingCatalog, Depends(get_ticketing_catalog)]
AssignmentRepo = Annotated[AttendeeAssignmentRepository, Depends(get_attendee_assignment_repo)]
TeamRepo = Annotated[TeamRepository, Depends(get_team_repo)]
AttendeeReader = Annotated[User, Depends(require_permission(Permission.READ_ATTENDEES))]
TeamManager = Annotated[User, Depends(require_permission(Permission.MANAGE_TEAMS))]
EventReader = Annotated[User, Depends(require_permission(Permission.READ_EVENTS))]
InviteeManager = Annotated[User, Depends(require_permission(Permission.MANAGE_INVITEES))]
ContentRepo = Annotated[ContentRepository, Depends(get_content_repo)]
InviteeRepo = Annotated[InviteeRepository, Depends(get_invitee_repo)]

_OCCURRENCE_NOT_FOUND = HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Occurrence not found")
_INVITEE_NOT_FOUND = HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invitee not found")


def _found(result, error: HTTPException = _OCCURRENCE_NOT_FOUND):
    if result is None:
        raise error
    return result


# ── Attendees ─────────────────────────────────────────────
@attendees_router.get(
    "/occurrences/{occurrence_id}/attendees",
    response_model=list[AttendeeResponse],
    operation_id="get_attendees",
)
async def get_attendees(
    occurrence_id: int, _: AttendeeReader, directory: Directory, catalog: Catalog, repo: AssignmentRepo
):
    return _found(await GetAttendeesQuery(directory, catalog, repo).execute(occurrence_id))


@attendees_router.put(
    "/occurrences/{occurrence_id}/attendees/{attendee_id}",
    response_model=AttendeeResponse,
    operation_id="update_attendee",
)
async def update_attendee(
    occurrence_id: int,
    attendee_id: str,
    body: AttendeeAssignmentRequest,
    _: TeamManager,
    directory: Directory,
    catalog: Catalog,
    repo: AssignmentRepo,
    team_repo: TeamRepo,
):
    result = await UpdateAttendeeCommand(directory, catalog, repo, team_repo).execute(
        occurrence_id, attendee_id, body
    )
    return _found(result, HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attendee not found"))


@attendees_router.patch(
    "/occurrences/{occurrence_id}/attendees",
    response_model=list[AttendeeResponse],
    operation_id="update_attendees",
)
async def update_attendees(
    occurrence_id: int,
    body: BulkAssignmentRequest,
    _: TeamManager,
    directory: Directory,
    catalog: Catalog,
    repo: AssignmentRepo,
    team_repo: TeamRepo,
):
    command = UpdateAttendeesCommand(directory, catalog, repo, team_repo)
    return _found(await command.execute(occurrence_id, body))


@attendees_router.post(
    "/occurrences/{occurrence_id}/attendees/assign-random-teams",
    response_model=list[AttendeeResponse],
    operation_id="assign_random_teams",
)
async def assign_random_teams(
    occurrence_id: int,
    _: TeamManager,
    directory: Directory,
    catalog: Catalog,
    repo: AssignmentRepo,
    team_repo: TeamRepo,
    reshuffle: bool = False,
):
    """Fill the teams with the attendees who have none, or reassign everyone with `reshuffle`."""
    command = AssignRandomTeamsCommand(directory, catalog, repo, team_repo)
    return _found(await command.execute(occurrence_id, reshuffle))


@attendees_router.get(
    "/occurrences/{occurrence_id}/attendees/csv",
    response_class=StreamingResponse,
    responses={200: {"content": {"text/csv": {}}}},
    operation_id="export_attendees_csv",
)
async def export_attendees_csv(
    occurrence_id: int,
    _: Annotated[User, Depends(require_permission(Permission.EXPORT_ATTENDEES))],
    directory: Directory,
    catalog: Catalog,
    repo: AssignmentRepo,
    team_repo: TeamRepo,
):
    export = _found(await ExportAttendeesCsvQuery(directory, catalog, repo, team_repo).execute(occurrence_id))
    return StreamingResponse(
        iter([export.content]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(export.filename)}"},
    )


# ── Teams ─────────────────────────────────────────────────
@teams_router.get(
    "/occurrences/{occurrence_id}/teams", response_model=list[TeamResponse], operation_id="get_teams"
)
async def get_teams(
    occurrence_id: int,
    _: EventReader,
    directory: Directory,
    catalog: Catalog,
    repo: TeamRepo,
    assignment_repo: AssignmentRepo,
):
    return _found(await GetTeamsQuery(directory, catalog, repo, assignment_repo).execute(occurrence_id))


@teams_router.post(
    "/occurrences/{occurrence_id}/teams",
    response_model=TeamResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="create_team",
)
async def create_team(
    occurrence_id: int,
    body: TeamRequest,
    _: TeamManager,
    directory: Directory,
    repo: TeamRepo,
    contents: ContentRepo,
):
    _found(await directory.find_occurrence(occurrence_id))
    return await CreateTeamCommand(repo, contents).execute(occurrence_id, body)


@teams_router.put("/teams/{team_id}", response_model=TeamResponse, operation_id="update_team")
async def update_team(
    team_id: int,
    body: TeamRequest,
    _: TeamManager,
    directory: Directory,
    catalog: Catalog,
    repo: TeamRepo,
    assignment_repo: AssignmentRepo,
    contents: ContentRepo,
):
    result = await UpdateTeamCommand(directory, catalog, repo, assignment_repo, contents).execute(
        team_id, body
    )
    return _found(result, HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Team not found"))


@teams_router.delete("/teams/{team_id}", status_code=status.HTTP_204_NO_CONTENT, operation_id="delete_team")
async def delete_team(team_id: int, _: TeamManager, repo: TeamRepo, assignment_repo: AssignmentRepo):
    if not await DeleteTeamCommand(repo, assignment_repo).execute(team_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Team not found")


# ── HelloAsso ─────────────────────────────────────────────
@helloasso_router.get(
    "/helloasso/events", response_model=list[TicketedEventResponse], operation_id="get_helloasso_events"
)
async def get_helloasso_events(_: EventReader, catalog: Catalog):
    return await GetTicketedEventsQuery(catalog).execute()


@helloasso_router.get(
    "/occurrences/{occurrence_id}/ticket-sales",
    response_model=TicketSalesResponse,
    operation_id="get_ticket_sales",
)
async def get_ticket_sales(
    occurrence_id: int,
    _: Annotated[User, Depends(require_permission(Permission.READ_SALES))],
    directory: Directory,
    catalog: Catalog,
):
    return _found(await GetTicketSalesQuery(directory, catalog).execute(occurrence_id, date.today()))


@helloasso_router.get(
    "/occurrences/{occurrence_id}/option-sales",
    response_model=list[OptionSalesResponse],
    operation_id="get_option_sales",
)
async def get_option_sales(occurrence_id: int, _: EventReader, directory: Directory, catalog: Catalog):
    return _found(await GetOptionSalesQuery(directory, catalog).execute(occurrence_id))


# ── Invitees ──────────────────────────────────────────────
# Admins only, like mailing: the invite list is personal data of people who may never buy a ticket.
@invitees_router.get(
    "/occurrences/{occurrence_id}/invitees", response_model=InviteesResponse, operation_id="get_invitees"
)
async def get_invitees(
    occurrence_id: int,
    _: InviteeManager,
    directory: Directory,
    catalog: Catalog,
    assignment_repo: AssignmentRepo,
    repo: InviteeRepo,
):
    return _found(await GetInviteesQuery(directory, catalog, assignment_repo, repo).execute(occurrence_id))


@invitees_router.post(
    "/occurrences/{occurrence_id}/invitees/import",
    response_model=InviteeImportResponse,
    operation_id="import_invitees",
)
async def import_invitees(
    occurrence_id: int,
    body: InviteeImportRequest,
    user: InviteeManager,
    directory: Directory,
    repo: InviteeRepo,
):
    return _found(await ImportInviteesCommand(directory, repo).execute(occurrence_id, body, user.email))


@invitees_router.post(
    "/occurrences/{occurrence_id}/invitees/from-holders",
    response_model=InviteHoldersResponse,
    operation_id="invite_holders",
)
async def invite_holders(
    occurrence_id: int,
    body: InviteHoldersRequest,
    user: InviteeManager,
    directory: Directory,
    catalog: Catalog,
    assignment_repo: AssignmentRepo,
    repo: InviteeRepo,
):
    command = InviteHoldersCommand(directory, catalog, assignment_repo, repo)
    return _found(await command.execute(occurrence_id, body, user.email))


def _state_route(path: str, operation_id: str, command_class, request_class, summary: str):
    """One admin route per action on several invitees: same arguments, same answer."""

    async def route(
        occurrence_id: int,
        body: request_class,  # type: ignore[valid-type]
        _: InviteeManager,
        directory: Directory,
        catalog: Catalog,
        assignment_repo: AssignmentRepo,
        repo: InviteeRepo,
    ):
        command = command_class(directory, catalog, assignment_repo, repo)
        return _found(await command.execute(occurrence_id, body))

    route.__name__ = operation_id
    route.__doc__ = summary
    invitees_router.post(
        f"/occurrences/{{occurrence_id}}/invitees/{path}",
        response_model=InviteesChangedResponse,
        operation_id=operation_id,
    )(route)


_state_route(
    "waitlist",
    "join_waitlist",
    JoinWaitlistCommand,
    InviteeIdsRequest,
    "Put invitees without a ticket on the waiting list (at the end).",
)
_state_route(
    "waitlist/remove",
    "leave_waitlist",
    LeaveWaitlistCommand,
    InviteeIdsRequest,
    "Take invitees off the waiting list (their offer is forgotten).",
)
_state_route(
    "offered",
    "mark_offered",
    MarkOfferedCommand,
    InviteeIdsRequest,
    "Record that a place was offered to these invitees.",
)
_state_route(
    "declined",
    "set_declined",
    SetDeclinedCommand,
    InviteesDeclinedRequest,
    "Record that invitees cannot come, or take it back.",
)
_state_route(
    "group",
    "set_group",
    SetGroupCommand,
    InviteesGroupRequest,
    "Move invitees to a group, or out of any group.",
)


@invitees_router.post(
    "/occurrences/{occurrence_id}/invitees/remove",
    response_model=InviteesDeletedResponse,
    operation_id="delete_invitees",
)
async def delete_invitees(
    occurrence_id: int, body: InviteeIdsRequest, _: InviteeManager, directory: Directory, repo: InviteeRepo
):
    deleted = _found(await DeleteInviteesCommand(directory, repo).execute(occurrence_id, body))
    return InviteesDeletedResponse(deleted=deleted)


@invitees_router.delete(
    "/occurrences/{occurrence_id}/invitees",
    response_model=InviteesDeletedResponse,
    operation_id="delete_occurrence_invitees",
)
async def delete_occurrence_invitees(
    occurrence_id: int, _: InviteeManager, directory: Directory, repo: InviteeRepo
):
    deleted = _found(await DeleteOccurrenceInviteesCommand(directory, repo).execute(occurrence_id))
    return InviteesDeletedResponse(deleted=deleted)


@invitees_router.put("/invitees/{invitee_id}", response_model=InviteeResponse, operation_id="update_invitee")
async def update_invitee(
    invitee_id: int,
    body: InviteeUpdateRequest,
    _: InviteeManager,
    directory: Directory,
    catalog: Catalog,
    assignment_repo: AssignmentRepo,
    repo: InviteeRepo,
):
    command = UpdateInviteeCommand(directory, catalog, assignment_repo, repo)
    return _found(await command.execute(invitee_id, body), _INVITEE_NOT_FOUND)


@invitees_router.put(
    "/invitees/{invitee_id}/link", response_model=InviteeResponse, operation_id="link_invitee"
)
async def link_invitee(
    invitee_id: int,
    body: InviteeLinkRequest,
    _: InviteeManager,
    directory: Directory,
    catalog: Catalog,
    assignment_repo: AssignmentRepo,
    repo: InviteeRepo,
):
    command = LinkInviteeCommand(directory, catalog, assignment_repo, repo)
    return _found(await command.execute(invitee_id, body), _INVITEE_NOT_FOUND)


@invitees_router.post(
    "/invitees/{invitee_id}/not-holders",
    response_model=InviteeResponse,
    operation_id="set_invitee_not_holders",
)
async def set_invitee_not_holders(
    invitee_id: int,
    body: InviteeNotHoldersRequest,
    _: InviteeManager,
    directory: Directory,
    catalog: Catalog,
    assignment_repo: AssignmentRepo,
    repo: InviteeRepo,
):
    command = SetNotHoldersCommand(directory, catalog, assignment_repo, repo)
    return _found(await command.execute(invitee_id, body), _INVITEE_NOT_FOUND)


@invitees_router.delete(
    "/invitees/{invitee_id}", status_code=status.HTTP_204_NO_CONTENT, operation_id="delete_invitee"
)
async def delete_invitee(invitee_id: int, _: InviteeManager, repo: InviteeRepo):
    if not await DeleteInviteeCommand(repo).execute(invitee_id):
        raise _INVITEE_NOT_FOUND
