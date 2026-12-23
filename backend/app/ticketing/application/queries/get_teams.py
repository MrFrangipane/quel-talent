from app.shared.domain.services.ticketing_catalog import TicketingCatalog
from app.ticketing.application.attendee_loader import count_team_members
from app.ticketing.application.dto.ticketing_dto import TeamResponse, to_team_response
from app.ticketing.domain.repositories.attendee_repository import AttendeeAssignmentRepository, TeamRepository
from app.ticketing.domain.services.occurrence_directory import OccurrenceDirectory


class GetTeamsQuery:
    """Teams of an occurrence with their headcount (computed, never stored)."""

    def __init__(
        self,
        directory: OccurrenceDirectory,
        catalog: TicketingCatalog,
        repo: TeamRepository,
        assignment_repo: AttendeeAssignmentRepository,
    ):
        self._directory = directory
        self._catalog = catalog
        self._repo = repo
        self._assignment_repo = assignment_repo

    async def execute(self, occurrence_id: int) -> list[TeamResponse] | None:
        occurrence = await self._directory.find_occurrence(occurrence_id)
        if occurrence is None:
            return None
        counts = await count_team_members(occurrence, self._catalog, self._assignment_repo)
        return [to_team_response(t, counts[t.id]) for t in await self._repo.get_all_teams(occurrence_id)]
