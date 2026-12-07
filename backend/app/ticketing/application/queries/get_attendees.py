import csv
import io
from dataclasses import dataclass

from app.shared.domain.services.ticketing_catalog import TicketingCatalog
from app.ticketing.application.attendee_loader import load_attendees
from app.ticketing.application.dto.ticketing_dto import AttendeeResponse, to_attendee_response
from app.ticketing.domain.repositories.attendee_repository import AttendeeAssignmentRepository, TeamRepository
from app.ticketing.domain.services.occurrence_directory import OccurrenceDirectory


class GetAttendeesQuery:
    def __init__(
        self, directory: OccurrenceDirectory, catalog: TicketingCatalog, repo: AttendeeAssignmentRepository
    ):
        self._directory = directory
        self._catalog = catalog
        self._repo = repo

    async def execute(self, occurrence_id: int) -> list[AttendeeResponse] | None:
        occurrence = await self._directory.find_occurrence(occurrence_id)
        if occurrence is None:
            return None
        return [to_attendee_response(a) for a in await load_attendees(occurrence, self._catalog, self._repo)]


@dataclass(frozen=True)
class CsvExport:
    filename: str
    content: str


class ExportAttendeesCsvQuery:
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

    async def execute(self, occurrence_id: int) -> CsvExport | None:
        occurrence = await self._directory.find_occurrence(occurrence_id)
        if occurrence is None:
            return None
        teams = {t.id: t.name for t in await self._team_repo.get_all_teams(occurrence_id)}
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(["email", "name", "surname", "is_staff", "team", "paid_options"])
        for attendee in await load_attendees(occurrence, self._catalog, self._repo):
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
        return CsvExport(
            f"{occurrence.event_name}-{occurrence.occurrence_name}-participants.csv", buffer.getvalue()
        )
