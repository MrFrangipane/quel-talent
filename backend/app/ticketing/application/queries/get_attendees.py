import csv
import io
from dataclasses import dataclass

from app.shared.domain.errors import NotFound
from app.shared.domain.services.ticketing_catalog import TicketingCatalog
from app.ticketing.application.attendee_loader import load_attendees
from app.ticketing.application.dto.ticketing_dto import AttendeeResponse, to_attendee_response
from app.ticketing.domain.repositories.attendee_repository import AttendeeAssignmentRepository, TeamRepository
from app.ticketing.domain.services.edition_directory import EditionDirectory


class GetAttendeesQuery:
    def __init__(
        self, directory: EditionDirectory, catalog: TicketingCatalog, repo: AttendeeAssignmentRepository
    ):
        self._directory = directory
        self._catalog = catalog
        self._repo = repo

    async def execute(self, edition_id: int) -> list[AttendeeResponse]:
        edition = await self._directory.find_edition(edition_id)
        if edition is None:
            raise NotFound("Edition not found")
        return [to_attendee_response(a) for a in await load_attendees(edition, self._catalog, self._repo)]


@dataclass(frozen=True)
class CsvExport:
    filename: str
    content: str


class ExportAttendeesCsvQuery:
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

    async def execute(self, edition_id: int) -> CsvExport:
        edition = await self._directory.find_edition(edition_id)
        if edition is None:
            raise NotFound("Edition not found")
        teams = {t.id: t.name for t in await self._team_repo.get_all_teams(edition_id)}
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(["email", "name", "surname", "is_staff", "team", "paid_options"])
        for attendee in await load_attendees(edition, self._catalog, self._repo):
            writer.writerow(
                [
                    attendee.email,
                    attendee.name,
                    attendee.surname,
                    attendee.is_staff,
                    teams.get(attendee.team_id, "") if attendee.team_id else "",
                    ":".join(attendee.paid_options),
                ]
            )
        return CsvExport(f"{edition.event_name}-{edition.edition_name}-participants.csv", buffer.getvalue())
