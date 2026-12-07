from collections import Counter

from app.ticketing.application.dto.ticketing_dto import TeamResponse, to_team_response
from app.ticketing.domain.repositories.attendee_repository import AttendeeAssignmentRepository, TeamRepository


class GetTeamsQuery:
    """Teams of an occurrence with their headcount (computed, never stored)."""

    def __init__(self, repo: TeamRepository, assignment_repo: AttendeeAssignmentRepository):
        self._repo = repo
        self._assignment_repo = assignment_repo

    async def execute(self, occurrence_id: int) -> list[TeamResponse]:
        counts = Counter(a.team_id for a in await self._assignment_repo.get_all_assignments(occurrence_id))
        return [
            to_team_response(t, counts.get(t.id, 0)) for t in await self._repo.get_all_teams(occurrence_id)
        ]
