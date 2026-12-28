from app.content.domain.models.content import ContentScope, merge_values
from app.content.domain.repositories.content_repository import ContentRepository
from app.shared.domain.errors import AlreadyExists
from app.shared.domain.services.ticketing_catalog import TicketingCatalog
from app.ticketing.application.attendee_loader import count_team_members
from app.ticketing.application.dto.ticketing_dto import TeamRequest, TeamResponse, to_team_response
from app.ticketing.domain.models.attendee import Team
from app.ticketing.domain.repositories.attendee_repository import AttendeeAssignmentRepository, TeamRepository
from app.ticketing.domain.services.occurrence_directory import OccurrenceDirectory


class _TeamContent:
    def __init__(self, contents: ContentRepository):
        self._contents = contents

    async def apply(self, team: Team, body: TeamRequest) -> Team:
        fields = await self._contents.get_fields(team.occurrence_id)
        team.name = body.name.strip()
        team.color = body.color
        team.secondary_color = body.secondary_color
        team.background_color = body.background_color
        team.text_color = body.text_color
        team.banner_url = body.banner_url
        team.logo_url = body.logo_url
        team.description = body.description.strip()
        team.field_values = merge_values(
            [f for f in fields if f.scope is ContentScope.TEAM], team.field_values, body.field_values
        )
        return team


class CreateTeamCommand:
    def __init__(self, repo: TeamRepository, contents: ContentRepository):
        self._repo = repo
        self._content = _TeamContent(contents)

    async def execute(self, occurrence_id: int, body: TeamRequest) -> TeamResponse:
        if await self._repo.find_team_by_name(occurrence_id, body.name.strip()):
            raise AlreadyExists("Une équipe porte déjà ce nom")
        team = await self._repo.save_team(
            await self._content.apply(Team(occurrence_id, body.name, body.color), body)
        )
        return to_team_response(team, 0)


class UpdateTeamCommand:
    def __init__(
        self,
        directory: OccurrenceDirectory,
        catalog: TicketingCatalog,
        repo: TeamRepository,
        assignment_repo: AttendeeAssignmentRepository,
        contents: ContentRepository,
    ):
        self._content = _TeamContent(contents)
        self._directory = directory
        self._catalog = catalog
        self._repo = repo
        self._assignment_repo = assignment_repo

    async def execute(self, team_id: int, body: TeamRequest) -> TeamResponse | None:
        team = await self._repo.find_team_by_id(team_id)
        if team is None:
            return None
        occurrence = await self._directory.find_occurrence(team.occurrence_id)
        if occurrence is None:
            return None
        homonym = await self._repo.find_team_by_name(team.occurrence_id, body.name.strip())
        if homonym and homonym.id != team_id:
            raise AlreadyExists("Une équipe porte déjà ce nom")
        saved = await self._repo.save_team(await self._content.apply(team, body))
        counts = await count_team_members(occurrence, self._catalog, self._assignment_repo)
        return to_team_response(saved, counts[team_id])


class DeleteTeamCommand:
    """Delete a team; its members become unassigned."""

    def __init__(self, repo: TeamRepository, assignment_repo: AttendeeAssignmentRepository):
        self._repo = repo
        self._assignment_repo = assignment_repo

    async def execute(self, team_id: int) -> bool:
        if await self._repo.find_team_by_id(team_id) is None:
            return False
        await self._assignment_repo.unassign_team(team_id)
        await self._repo.delete_team(team_id)
        return True
