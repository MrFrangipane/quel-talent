from app.shared.domain.errors import NotFound
from app.shared.domain.services.ticketing_catalog import TicketingCatalog
from app.ticketing.application.attendee_loader import count_team_members
from app.ticketing.application.dto.ticketing_dto import TeamResponse, to_team_response
from app.ticketing.domain.repositories.attendee_repository import AttendeeAssignmentRepository, TeamRepository
from app.ticketing.domain.services.edition_directory import EditionDirectory


class GetTeamsQuery:
    """Teams of an edition with their headcount (computed, never stored)."""

    def __init__(
        self,
        directory: EditionDirectory,
        catalog: TicketingCatalog,
        repo: TeamRepository,
        assignment_repo: AttendeeAssignmentRepository,
    ):
        self._directory = directory
        self._catalog = catalog
        self._repo = repo
        self._assignment_repo = assignment_repo

    async def execute(self, edition_id: int) -> list[TeamResponse]:
        edition = await self._directory.find_edition(edition_id)
        if edition is None:
            raise NotFound("Edition not found")
        counts = await count_team_members(edition, self._catalog, self._assignment_repo)
        return [to_team_response(t, counts[t.id]) for t in await self._repo.get_all_teams(edition_id)]
