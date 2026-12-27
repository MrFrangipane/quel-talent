from app.shared.domain.services.ticketing_catalog import TicketingCatalog
from app.ticketing.application.attendee_loader import load_attendees
from app.ticketing.application.dto.ticketing_dto import InviteesResponse, to_invitees_response
from app.ticketing.domain.repositories.attendee_repository import AttendeeAssignmentRepository
from app.ticketing.domain.repositories.invitee_repository import InviteeRepository
from app.ticketing.domain.services.invitee_matching import match_invitees
from app.ticketing.domain.services.occurrence_directory import OccurrenceDirectory


class GetInviteesQuery:
    """The invite list of an occurrence with who bought a ticket, and the holders nobody invited."""

    def __init__(
        self,
        directory: OccurrenceDirectory,
        catalog: TicketingCatalog,
        assignment_repo: AttendeeAssignmentRepository,
        repo: InviteeRepository,
    ):
        self._directory = directory
        self._catalog = catalog
        self._assignment_repo = assignment_repo
        self._repo = repo

    async def execute(self, occurrence_id: int) -> InviteesResponse | None:
        occurrence = await self._directory.find_occurrence(occurrence_id)
        if occurrence is None:
            return None
        invitees = await self._repo.get_invitees(occurrence_id)
        attendees = await load_attendees(occurrence, self._catalog, self._assignment_repo)
        return to_invitees_response(invitees, match_invitees(invitees, attendees))
