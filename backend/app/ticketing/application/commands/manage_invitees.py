from app.shared.domain.errors import AlreadyExists, BusinessRuleViolation, StateConflict
from app.shared.domain.services.ticketing_catalog import TicketingCatalog
from app.ticketing.application.attendee_loader import load_attendees
from app.ticketing.application.dto.ticketing_dto import (
    InviteeImportRequest,
    InviteeImportResponse,
    InviteeLinkRequest,
    InviteeResponse,
    InviteeUpdateRequest,
    InviteHoldersRequest,
    InviteHoldersResponse,
    RejectedLineResponse,
    to_invitee_response,
)
from app.ticketing.domain.models.invitee import Invitee, normalize_email
from app.ticketing.domain.repositories.attendee_repository import AttendeeAssignmentRepository
from app.ticketing.domain.repositories.invitee_repository import InviteeRepository
from app.ticketing.domain.services.invitee_import import is_valid_email, parse_invitees
from app.ticketing.domain.services.invitee_matching import match_invitees
from app.ticketing.domain.services.occurrence_directory import OccurrenceDirectory


async def _invitee_response(
    invitee: Invitee,
    directory: OccurrenceDirectory,
    catalog: TicketingCatalog,
    assignment_repo: AttendeeAssignmentRepository,
    repo: InviteeRepository,
) -> InviteeResponse:
    """The invitee with its ticket matching recomputed after a change."""
    occurrence = await directory.find_occurrence(invitee.occurrence_id)
    attendees = await load_attendees(occurrence, catalog, assignment_repo) if occurrence else []
    matching = match_invitees(await repo.get_invitees(invitee.occurrence_id), attendees)
    match = matching.match_of(invitee.id or 0)
    assert match is not None
    return to_invitee_response(match)


class _InviteeCommand:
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

    async def _response(self, invitee: Invitee) -> InviteeResponse:
        saved = await self._repo.save_invitee(invitee)
        return await _invitee_response(
            saved, self._directory, self._catalog, self._assignment_repo, self._repo
        )


class ImportInviteesCommand:
    """Adds the pasted people to the invite list. Emails already on it are left as they are."""

    def __init__(self, directory: OccurrenceDirectory, repo: InviteeRepository):
        self._directory = directory
        self._repo = repo

    async def execute(
        self, occurrence_id: int, body: InviteeImportRequest, user_email: str
    ) -> InviteeImportResponse | None:
        if await self._directory.find_occurrence(occurrence_id) is None:
            return None
        parsed = parse_invitees(body.text)
        known = {invitee.email for invitee in await self._repo.get_invitees(occurrence_id)}
        new = [row for row in parsed.rows if row.email not in known]
        group = body.group.strip()
        await self._repo.add_invitees(
            [
                Invitee(
                    occurrence_id=occurrence_id,
                    email=row.email,
                    first_name=row.first_name,
                    last_name=row.last_name,
                    group=group,
                    added_by_email=user_email,
                )
                for row in new
            ]
        )
        return InviteeImportResponse(
            added=len(new),
            already_invited=len(parsed.rows) - len(new),
            rejected=[
                RejectedLineResponse(line=r.line, text=r.text, reason=r.reason) for r in parsed.rejected
            ],
        )


class InviteHoldersCommand(_InviteeCommand):
    """Adds ticket holders nobody invited to the list, e.g. after a legacy import or a sale outside the
    invitations. Each new invitee is linked to its ticket, so it is that holder even among a group's tickets.
    One email is on the list once: the second ticket bought with an email is skipped."""

    async def execute(
        self, occurrence_id: int, body: InviteHoldersRequest, user_email: str
    ) -> InviteHoldersResponse | None:
        occurrence = await self._directory.find_occurrence(occurrence_id)
        if occurrence is None:
            return None
        attendees = await load_attendees(occurrence, self._catalog, self._assignment_repo)
        invitees = await self._repo.get_invitees(occurrence_id)
        uninvited = {holder.id: holder for holder in match_invitees(invitees, attendees).uninvited}
        known = {invitee.email for invitee in invitees}
        group = body.group.strip()
        new: list[Invitee] = []
        for attendee_id in dict.fromkeys(body.attendee_ids):
            holder = uninvited.get(attendee_id)
            email = normalize_email(holder.email) if holder else ""
            if holder is None or not is_valid_email(email) or email in known:
                continue
            known.add(email)
            new.append(
                Invitee(
                    occurrence_id=occurrence_id,
                    email=email,
                    first_name=holder.name.strip(),
                    last_name=holder.surname.strip(),
                    group=group,
                    added_by_email=user_email,
                    linked_attendee_id=holder.id,
                )
            )
        await self._repo.add_invitees(new)
        return InviteHoldersResponse(added=len(new), skipped=len(body.attendee_ids) - len(new))


class UpdateInviteeCommand(_InviteeCommand):
    async def execute(self, invitee_id: int, body: InviteeUpdateRequest) -> InviteeResponse | None:
        invitee = await self._repo.find_invitee(invitee_id)
        if invitee is None:
            return None
        email = normalize_email(body.email)
        if not is_valid_email(email):
            raise BusinessRuleViolation("Adresse email invalide")
        if email != invitee.email:
            other = await self._repo.find_by_email(invitee.occurrence_id, email)
            if other is not None:
                raise AlreadyExists("Cette adresse est déjà sur la liste des invités")
        invitee.email = email
        invitee.first_name = body.first_name.strip()
        invitee.last_name = body.last_name.strip()
        invitee.group = body.group.strip()
        return await self._response(invitee)


class LinkInviteeCommand(_InviteeCommand):
    """Says which ticket holder an invitee is, when they bought under another email or name."""

    async def execute(self, invitee_id: int, body: InviteeLinkRequest) -> InviteeResponse | None:
        invitee = await self._repo.find_invitee(invitee_id)
        if invitee is None:
            return None
        if body.attendee_id is not None:
            occurrence = await self._directory.find_occurrence(invitee.occurrence_id)
            attendees = (
                await load_attendees(occurrence, self._catalog, self._assignment_repo) if occurrence else []
            )
            if all(attendee.id != body.attendee_id for attendee in attendees):
                raise BusinessRuleViolation("Ce billet n'est pas un billet de cette édition")
            other = await self._repo.find_by_linked_attendee(invitee.occurrence_id, body.attendee_id)
            if other is not None and other.id != invitee.id:
                raise StateConflict(f"Ce billet est déjà lié à {other.full_name or other.email}")
        invitee.linked_attendee_id = body.attendee_id
        return await self._response(invitee)


class DeleteInviteeCommand:
    def __init__(self, repo: InviteeRepository):
        self._repo = repo

    async def execute(self, invitee_id: int) -> bool:
        return await self._repo.delete_invitee(invitee_id)


class DeleteOccurrenceInviteesCommand:
    """Empties the invite list of an occurrence (e.g. some time after the event)."""

    def __init__(self, directory: OccurrenceDirectory, repo: InviteeRepository):
        self._directory = directory
        self._repo = repo

    async def execute(self, occurrence_id: int) -> int | None:
        if await self._directory.find_occurrence(occurrence_id) is None:
            return None
        return await self._repo.delete_invitees(occurrence_id)
