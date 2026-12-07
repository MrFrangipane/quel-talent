import random

from app.shared.domain.errors import BusinessRuleViolation, StateConflict
from app.shared.domain.services.ticketing_catalog import TicketingCatalog
from app.ticketing.application.attendee_loader import load_attendees
from app.ticketing.application.dto.ticketing_dto import (
    AttendeeAssignmentRequest,
    AttendeeResponse,
    to_attendee_response,
)
from app.ticketing.domain.models.attendee import AttendeeAssignment
from app.ticketing.domain.repositories.attendee_repository import AttendeeAssignmentRepository, TeamRepository
from app.ticketing.domain.services.occurrence_directory import OccurrenceDirectory
from app.ticketing.domain.services.team_assignment import TeamAssignmentError, assign_random_teams


class UpdateAttendeeCommand:
    def __init__(
        self,
        directory: OccurrenceDirectory,
        catalog: TicketingCatalog,
        repo: AttendeeAssignmentRepository,
        team_repo: TeamRepository,
    ):
        self._directory = directory
        self._catalog = catalog
        self._repo = repo
        self._team_repo = team_repo

    async def execute(
        self, occurrence_id: int, attendee_id: str, body: AttendeeAssignmentRequest
    ) -> AttendeeResponse | None:
        occurrence = await self._directory.find_occurrence(occurrence_id)
        if occurrence is None:
            return None
        attendee = next(
            (a for a in await load_attendees(occurrence, self._catalog, self._repo) if a.id == attendee_id),
            None,
        )
        if attendee is None:
            return None
        if body.team_id is not None:
            team = await self._team_repo.find_team_by_id(body.team_id)
            if team is None or team.occurrence_id != occurrence_id:
                raise BusinessRuleViolation("Équipe inconnue pour cette occurrence")
        await self._repo.save_assignment(
            AttendeeAssignment(attendee_id, occurrence_id, is_staff=body.is_staff, team_id=body.team_id)
        )
        return AttendeeResponse(**{**to_attendee_response(attendee).model_dump(), **body.model_dump()})


class AssignRandomTeamsCommand:
    def __init__(
        self,
        directory: OccurrenceDirectory,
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

    async def execute(self, occurrence_id: int) -> list[AttendeeResponse] | None:
        occurrence = await self._directory.find_occurrence(occurrence_id)
        if occurrence is None:
            return None
        attendees = await load_attendees(occurrence, self._catalog, self._repo)
        team_ids = [t.id for t in await self._team_repo.get_all_teams(occurrence_id)]
        assignments = [AttendeeAssignment(a.id, occurrence_id, a.is_staff, a.team_id) for a in attendees]
        before = {a.attendee_id: a.team_id for a in assignments}
        try:
            assign_random_teams(assignments, team_ids, self._rng)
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
    """Maintenance: forget every staff flag and team assignment of an occurrence."""

    def __init__(self, repo: AttendeeAssignmentRepository):
        self._repo = repo

    async def execute(self, occurrence_id: int) -> int:
        return await self._repo.delete_assignments(occurrence_id)
