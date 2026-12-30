from datetime import date
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, status
from fastapi.responses import StreamingResponse

from app.content.dependencies import get_content_repo
from app.content.domain.repositories.content_repository import ContentRepository
from app.identity.dependencies import require_permission
from app.identity.domain.models.permission import Permission
from app.identity.domain.models.user import User
from app.organizations.dependencies import get_ticketing_catalog
from app.shared.domain.services.ticketing_catalog import TicketingCatalog
from app.ticketing.application.commands.assign_attendees import (
    AssignRandomTeamsCommand,
    UpdateAttendeeCommand,
    UpdateAttendeesCommand,
)
from app.ticketing.application.commands.manage_invitees import (
    DeleteEditionInviteesCommand,
    DeleteInviteeCommand,
    DeleteInviteesCommand,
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
    get_edition_directory,
    get_invitee_repo,
    get_team_repo,
)
from app.ticketing.domain.repositories.attendee_repository import AttendeeAssignmentRepository, TeamRepository
from app.ticketing.domain.repositories.invitee_repository import InviteeRepository
from app.ticketing.domain.services.edition_directory import EditionDirectory

attendees_router = APIRouter()
teams_router = APIRouter()
helloasso_router = APIRouter()
invitees_router = APIRouter()

Directory = Annotated[EditionDirectory, Depends(get_edition_directory)]
Catalog = Annotated[TicketingCatalog, Depends(get_ticketing_catalog)]
AssignmentRepo = Annotated[AttendeeAssignmentRepository, Depends(get_attendee_assignment_repo)]
TeamRepo = Annotated[TeamRepository, Depends(get_team_repo)]
AttendeeReader = Annotated[User, Depends(require_permission(Permission.READ_ATTENDEES))]
TeamManager = Annotated[User, Depends(require_permission(Permission.MANAGE_TEAMS))]
EventReader = Annotated[User, Depends(require_permission(Permission.READ_EVENTS))]
InviteeManager = Annotated[User, Depends(require_permission(Permission.MANAGE_INVITEES))]
ContentRepo = Annotated[ContentRepository, Depends(get_content_repo)]
InviteeRepo = Annotated[InviteeRepository, Depends(get_invitee_repo)]


# ── Attendees ─────────────────────────────────────────────
@attendees_router.get(
    "/editions/{edition_id}/attendees",
    response_model=list[AttendeeResponse],
    operation_id="get_attendees",
)
async def get_attendees(
    edition_id: int, _: AttendeeReader, directory: Directory, catalog: Catalog, repo: AssignmentRepo
):
    return await GetAttendeesQuery(directory, catalog, repo).execute(edition_id)


@attendees_router.put(
    "/editions/{edition_id}/attendees/{attendee_id}",
    response_model=AttendeeResponse,
    operation_id="update_attendee",
)
async def update_attendee(
    edition_id: int,
    attendee_id: str,
    body: AttendeeAssignmentRequest,
    _: TeamManager,
    directory: Directory,
    catalog: Catalog,
    repo: AssignmentRepo,
    team_repo: TeamRepo,
):
    return await UpdateAttendeeCommand(directory, catalog, repo, team_repo).execute(
        edition_id, attendee_id, body
    )


@attendees_router.patch(
    "/editions/{edition_id}/attendees",
    response_model=list[AttendeeResponse],
    operation_id="update_attendees",
)
async def update_attendees(
    edition_id: int,
    body: BulkAssignmentRequest,
    _: TeamManager,
    directory: Directory,
    catalog: Catalog,
    repo: AssignmentRepo,
    team_repo: TeamRepo,
):
    command = UpdateAttendeesCommand(directory, catalog, repo, team_repo)
    return await command.execute(edition_id, body)


@attendees_router.post(
    "/editions/{edition_id}/attendees/assign-random-teams",
    response_model=list[AttendeeResponse],
    operation_id="assign_random_teams",
)
async def assign_random_teams(
    edition_id: int,
    _: TeamManager,
    directory: Directory,
    catalog: Catalog,
    repo: AssignmentRepo,
    team_repo: TeamRepo,
    reshuffle: bool = False,
):
    """Fill the teams with the attendees who have none, or reassign everyone with `reshuffle`."""
    command = AssignRandomTeamsCommand(directory, catalog, repo, team_repo)
    return await command.execute(edition_id, reshuffle)


@attendees_router.get(
    "/editions/{edition_id}/attendees/csv",
    response_class=StreamingResponse,
    responses={200: {"content": {"text/csv": {}}}},
    operation_id="export_attendees_csv",
)
async def export_attendees_csv(
    edition_id: int,
    _: Annotated[User, Depends(require_permission(Permission.EXPORT_ATTENDEES))],
    directory: Directory,
    catalog: Catalog,
    repo: AssignmentRepo,
    team_repo: TeamRepo,
):
    export = await ExportAttendeesCsvQuery(directory, catalog, repo, team_repo).execute(edition_id)
    return StreamingResponse(
        iter([export.content]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(export.filename)}"},
    )


# ── Teams ─────────────────────────────────────────────────
@teams_router.get("/editions/{edition_id}/teams", response_model=list[TeamResponse], operation_id="get_teams")
async def get_teams(
    edition_id: int,
    _: EventReader,
    directory: Directory,
    catalog: Catalog,
    repo: TeamRepo,
    assignment_repo: AssignmentRepo,
):
    return await GetTeamsQuery(directory, catalog, repo, assignment_repo).execute(edition_id)


@teams_router.post(
    "/editions/{edition_id}/teams",
    response_model=TeamResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="create_team",
)
async def create_team(
    edition_id: int,
    body: TeamRequest,
    _: TeamManager,
    directory: Directory,
    repo: TeamRepo,
    contents: ContentRepo,
):
    return await CreateTeamCommand(directory, repo, contents).execute(edition_id, body)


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
    return await UpdateTeamCommand(directory, catalog, repo, assignment_repo, contents).execute(team_id, body)


@teams_router.delete("/teams/{team_id}", status_code=status.HTTP_204_NO_CONTENT, operation_id="delete_team")
async def delete_team(team_id: int, _: TeamManager, repo: TeamRepo, assignment_repo: AssignmentRepo):
    await DeleteTeamCommand(repo, assignment_repo).execute(team_id)


# ── HelloAsso ─────────────────────────────────────────────
@helloasso_router.get(
    "/helloasso/events", response_model=list[TicketedEventResponse], operation_id="get_helloasso_events"
)
async def get_helloasso_events(_: EventReader, catalog: Catalog):
    return await GetTicketedEventsQuery(catalog).execute()


@helloasso_router.get(
    "/editions/{edition_id}/ticket-sales",
    response_model=TicketSalesResponse,
    operation_id="get_ticket_sales",
)
async def get_ticket_sales(
    edition_id: int,
    _: Annotated[User, Depends(require_permission(Permission.READ_SALES))],
    directory: Directory,
    catalog: Catalog,
):
    return await GetTicketSalesQuery(directory, catalog).execute(edition_id, date.today())


@helloasso_router.get(
    "/editions/{edition_id}/option-sales",
    response_model=list[OptionSalesResponse],
    operation_id="get_option_sales",
)
async def get_option_sales(edition_id: int, _: EventReader, directory: Directory, catalog: Catalog):
    return await GetOptionSalesQuery(directory, catalog).execute(edition_id)


# ── Invitees ──────────────────────────────────────────────
# For the communication role, like mailing: the invite list is personal data of people who may never buy a
# ticket.
@invitees_router.get(
    "/editions/{edition_id}/invitees", response_model=InviteesResponse, operation_id="get_invitees"
)
async def get_invitees(
    edition_id: int,
    _: InviteeManager,
    directory: Directory,
    catalog: Catalog,
    assignment_repo: AssignmentRepo,
    repo: InviteeRepo,
):
    return await GetInviteesQuery(directory, catalog, assignment_repo, repo).execute(edition_id)


@invitees_router.post(
    "/editions/{edition_id}/invitees/import",
    response_model=InviteeImportResponse,
    operation_id="import_invitees",
)
async def import_invitees(
    edition_id: int,
    body: InviteeImportRequest,
    user: InviteeManager,
    directory: Directory,
    repo: InviteeRepo,
):
    return await ImportInviteesCommand(directory, repo).execute(edition_id, body, user.email)


@invitees_router.post(
    "/editions/{edition_id}/invitees/from-holders",
    response_model=InviteHoldersResponse,
    operation_id="invite_holders",
)
async def invite_holders(
    edition_id: int,
    body: InviteHoldersRequest,
    user: InviteeManager,
    directory: Directory,
    catalog: Catalog,
    assignment_repo: AssignmentRepo,
    repo: InviteeRepo,
):
    command = InviteHoldersCommand(directory, catalog, assignment_repo, repo)
    return await command.execute(edition_id, body, user.email)


@invitees_router.post(
    "/editions/{edition_id}/invitees/waitlist",
    response_model=InviteesChangedResponse,
    operation_id="join_waitlist",
)
async def join_waitlist(
    edition_id: int,
    body: InviteeIdsRequest,
    _: InviteeManager,
    directory: Directory,
    catalog: Catalog,
    assignment_repo: AssignmentRepo,
    repo: InviteeRepo,
):
    """Put invitees without a ticket on the waiting list (at the end)."""
    return await JoinWaitlistCommand(directory, catalog, assignment_repo, repo).execute(edition_id, body)


@invitees_router.post(
    "/editions/{edition_id}/invitees/waitlist/remove",
    response_model=InviteesChangedResponse,
    operation_id="leave_waitlist",
)
async def leave_waitlist(
    edition_id: int,
    body: InviteeIdsRequest,
    _: InviteeManager,
    directory: Directory,
    catalog: Catalog,
    assignment_repo: AssignmentRepo,
    repo: InviteeRepo,
):
    """Take invitees off the waiting list (their offer is forgotten)."""
    return await LeaveWaitlistCommand(directory, catalog, assignment_repo, repo).execute(edition_id, body)


@invitees_router.post(
    "/editions/{edition_id}/invitees/offered",
    response_model=InviteesChangedResponse,
    operation_id="mark_offered",
)
async def mark_offered(
    edition_id: int,
    body: InviteeIdsRequest,
    _: InviteeManager,
    directory: Directory,
    catalog: Catalog,
    assignment_repo: AssignmentRepo,
    repo: InviteeRepo,
):
    """Record that a place was offered to these invitees."""
    return await MarkOfferedCommand(directory, catalog, assignment_repo, repo).execute(edition_id, body)


@invitees_router.post(
    "/editions/{edition_id}/invitees/declined",
    response_model=InviteesChangedResponse,
    operation_id="set_declined",
)
async def set_declined(
    edition_id: int,
    body: InviteesDeclinedRequest,
    _: InviteeManager,
    directory: Directory,
    catalog: Catalog,
    assignment_repo: AssignmentRepo,
    repo: InviteeRepo,
):
    """Record that invitees cannot come, or take it back."""
    return await SetDeclinedCommand(directory, catalog, assignment_repo, repo).execute(edition_id, body)


@invitees_router.post(
    "/editions/{edition_id}/invitees/group",
    response_model=InviteesChangedResponse,
    operation_id="set_group",
)
async def set_group(
    edition_id: int,
    body: InviteesGroupRequest,
    _: InviteeManager,
    directory: Directory,
    catalog: Catalog,
    assignment_repo: AssignmentRepo,
    repo: InviteeRepo,
):
    """Move invitees to a group, or out of any group."""
    return await SetGroupCommand(directory, catalog, assignment_repo, repo).execute(edition_id, body)


@invitees_router.post(
    "/editions/{edition_id}/invitees/remove",
    response_model=InviteesDeletedResponse,
    operation_id="delete_invitees",
)
async def delete_invitees(
    edition_id: int, body: InviteeIdsRequest, _: InviteeManager, directory: Directory, repo: InviteeRepo
):
    deleted = await DeleteInviteesCommand(directory, repo).execute(edition_id, body)
    return InviteesDeletedResponse(deleted=deleted)


@invitees_router.delete(
    "/editions/{edition_id}/invitees",
    response_model=InviteesDeletedResponse,
    operation_id="delete_edition_invitees",
)
async def delete_edition_invitees(
    edition_id: int, _: InviteeManager, directory: Directory, repo: InviteeRepo
):
    deleted = await DeleteEditionInviteesCommand(directory, repo).execute(edition_id)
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
    return await command.execute(invitee_id, body)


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
    return await command.execute(invitee_id, body)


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
    return await command.execute(invitee_id, body)


@invitees_router.delete(
    "/invitees/{invitee_id}", status_code=status.HTTP_204_NO_CONTENT, operation_id="delete_invitee"
)
async def delete_invitee(invitee_id: int, _: InviteeManager, repo: InviteeRepo):
    await DeleteInviteeCommand(repo).execute(invitee_id)
