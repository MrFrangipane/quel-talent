import random

from app.shared.domain.errors import BusinessRuleViolation, NotFound, StateConflict
from app.shared.domain.services.ticketing_catalog import TicketingCatalog
from app.ticketing.application.attendee_loader import load_attendees
from app.ticketing.application.dto.ticketing_dto import (
    AttendeeAssignmentRequest,
    AttendeeResponse,
    BulkAssignmentRequest,
    to_attendee_response,
)
from app.ticketing.domain.models.attendee import AttendeeAssignment
from app.ticketing.domain.repositories.attendee_repository import AttendeeAssignmentRepository, TeamRepository
from app.ticketing.domain.services.edition_directory import EditionDirectory
from app.ticketing.domain.services.team_assignment import TeamAssignmentError, assign_random_teams


class UpdateAttendeeCommand:
    def __init__(
        self,
        directory: EditionDirectory,
        catalog: TicketingCatalog,
        repo: AttendeeAssignmentRepository,
        team_repo: TeamRepository,
    ):
        self._directory = directory
        self._catalog = catalog
        self._repo = repo
        self._team_repo = team_repo

    async def execute(
        self, edition_id: int, attendee_id: str, body: AttendeeAssignmentRequest
    ) -> AttendeeResponse:
        edition = await self._directory.find_edition(edition_id)
        if edition is None:
            raise NotFound("Edition not found")
        attendee = next(
            (a for a in await load_attendees(edition, self._catalog, self._repo) if a.id == attendee_id),
            None,
        )
        if attendee is None:
            raise NotFound("Attendee not found")
        if body.team_id is not None:
            await _check_team(self._team_repo, body.team_id, edition_id)
        await self._repo.save_assignment(
            AttendeeAssignment(attendee_id, edition_id, is_staff=body.is_staff, team_id=body.team_id)
        )
        return AttendeeResponse(**{**to_attendee_response(attendee).model_dump(), **body.model_dump()})


class UpdateAttendeesCommand:
    """Apply one change to several attendees. Ids that no longer hold a ticket (refunded since the page
    was loaded) are skipped. Returns every attendee of the edition."""

    def __init__(
        self,
        directory: EditionDirectory,
        catalog: TicketingCatalog,
        repo: AttendeeAssignmentRepository,
        team_repo: TeamRepository,
    ):
        self._directory = directory
        self._catalog = catalog
        self._repo = repo
        self._team_repo = team_repo

    async def execute(self, edition_id: int, body: BulkAssignmentRequest) -> list[AttendeeResponse]:
        edition = await self._directory.find_edition(edition_id)
        if edition is None:
            raise NotFound("Edition not found")
        if body.team_id is not None:
            await _check_team(self._team_repo, body.team_id, edition_id)
        ids = set(body.attendee_ids)
        for attendee in await load_attendees(edition, self._catalog, self._repo):
            if attendee.id not in ids:
                continue
            keeps_team = body.team_id is None and not body.remove_from_team
            await self._repo.save_assignment(
                AttendeeAssignment(
                    attendee.id,
                    edition_id,
                    is_staff=attendee.is_staff if body.is_staff is None else body.is_staff,
                    team_id=attendee.team_id if keeps_team else body.team_id,
                )
            )
        return [to_attendee_response(a) for a in await load_attendees(edition, self._catalog, self._repo)]


async def _check_team(repo: TeamRepository, team_id: int, edition_id: int) -> None:
    team = await repo.find_team_by_id(team_id)
    if team is None or team.edition_id != edition_id:
        raise BusinessRuleViolation("Équipe inconnue pour cette édition")


class AssignRandomTeamsCommand:
    def __init__(
        self,
        directory: EditionDirectory,
        catalog: TicketingCatalog,
        repo: AttendeeAssignmentRepository,
        team_repo: TeamRepository,
        rng: random.Random | None = None,
    ):
        self._directory = directory
        self._catalog = catalog
        self._repo = repo
        self._team_repo = team_repo
        self._rng = rng

    async def execute(self, edition_id: int, reshuffle: bool = False) -> list[AttendeeResponse]:
        edition = await self._directory.find_edition(edition_id)
        if edition is None:
            raise NotFound("Edition not found")
        attendees = await load_attendees(edition, self._catalog, self._repo)
        team_ids = [t.id for t in await self._team_repo.get_all_teams(edition_id)]
        assignments = [AttendeeAssignment(a.id, edition_id, a.is_staff, a.team_id) for a in attendees]
        before = {a.attendee_id: a.team_id for a in assignments}
        try:
            assign_random_teams(assignments, team_ids, self._rng, reshuffle)
        except TeamAssignmentError as error:
            raise StateConflict(str(error)) from error

        for assignment in assignments:
            if assignment.team_id != before[assignment.attendee_id]:
                await self._repo.save_assignment(assignment)
        return _to_responses(attendees, {a.attendee_id: a.team_id for a in assignments})


def _to_responses(attendees: list, team_by_attendee: dict[str, int | None]) -> list[AttendeeResponse]:
    return [
        AttendeeResponse(**{**to_attendee_response(a).model_dump(), "team_id": team_by_attendee[a.id]})
        for a in attendees
    ]


class DeleteAttendeeAssignmentsCommand:
    """Maintenance: forget every staff flag and team assignment of an edition."""

    def __init__(self, repo: AttendeeAssignmentRepository):
        self._repo = repo

    async def execute(self, edition_id: int) -> int:
        return await self._repo.delete_assignments(edition_id)
