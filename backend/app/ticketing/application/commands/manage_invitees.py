import datetime
from abc import ABC, abstractmethod

from app.shared.domain.clock import utc_now
from app.shared.domain.errors import AlreadyExists, BusinessRuleViolation, NotFound, StateConflict
from app.shared.domain.services.ticketing_catalog import TicketingCatalog
from app.ticketing.application.attendee_loader import load_attendees
from app.ticketing.application.dto.ticketing_dto import (
    InviteeIdsRequest,
    InviteeImportRequest,
    InviteeImportResponse,
    InviteeLinkRequest,
    InviteeNotHoldersRequest,
    InviteeResponse,
    InviteesChangedResponse,
    InviteesDeclinedRequest,
    InviteesGroupRequest,
    InviteeUpdateRequest,
    InviteHoldersRequest,
    InviteHoldersResponse,
    RejectedLineResponse,
    to_invitee_response,
)
from app.ticketing.domain.models.invitee import Invitee, normalize_email
from app.ticketing.domain.repositories.attendee_repository import AttendeeAssignmentRepository
from app.ticketing.domain.repositories.invitee_repository import InviteeRepository
from app.ticketing.domain.services.edition_directory import EditionDirectory
from app.ticketing.domain.services.invitee_import import is_valid_email, parse_invitees
from app.ticketing.domain.services.invitee_matching import match_invitees


async def _invitee_response(
    invitee: Invitee,
    directory: EditionDirectory,
    catalog: TicketingCatalog,
    assignment_repo: AttendeeAssignmentRepository,
    repo: InviteeRepository,
) -> InviteeResponse:
    """The invitee with its ticket matching recomputed after a change."""
    edition = await directory.find_edition(invitee.edition_id)
    attendees = await load_attendees(edition, catalog, assignment_repo) if edition else []
    matching = match_invitees(await repo.get_invitees(invitee.edition_id), attendees)
    match = matching.match_of(invitee.id or 0)
    assert match is not None
    return to_invitee_response(match, *matching.states()[invitee.id or 0])


class _InviteeCommand:
    def __init__(
        self,
        directory: EditionDirectory,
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

    def __init__(self, directory: EditionDirectory, repo: InviteeRepository):
        self._directory = directory
        self._repo = repo

    async def execute(
        self, edition_id: int, body: InviteeImportRequest, user_email: str
    ) -> InviteeImportResponse:
        if await self._directory.find_edition(edition_id) is None:
            raise NotFound("Edition not found")
        parsed = parse_invitees(body.text)
        known = {invitee.email for invitee in await self._repo.get_invitees(edition_id)}
        new = [row for row in parsed.rows if row.email not in known]
        group = body.group.strip()
        await self._repo.add_invitees(
            [
                Invitee(
                    edition_id=edition_id,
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
        self, edition_id: int, body: InviteHoldersRequest, user_email: str
    ) -> InviteHoldersResponse:
        edition = await self._directory.find_edition(edition_id)
        if edition is None:
            raise NotFound("Edition not found")
        attendees = await load_attendees(edition, self._catalog, self._assignment_repo)
        invitees = await self._repo.get_invitees(edition_id)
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
                    edition_id=edition_id,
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
    async def execute(self, invitee_id: int, body: InviteeUpdateRequest) -> InviteeResponse:
        invitee = await self._repo.find_invitee(invitee_id)
        if invitee is None:
            raise NotFound("Invitee not found")
        email = normalize_email(body.email)
        if not is_valid_email(email):
            raise BusinessRuleViolation("Adresse email invalide")
        if email != invitee.email:
            other = await self._repo.find_by_email(invitee.edition_id, email)
            if other is not None:
                raise AlreadyExists("Cette adresse est déjà sur la liste des invités")
        invitee.email = email
        invitee.first_name = body.first_name.strip()
        invitee.last_name = body.last_name.strip()
        return await self._response(invitee)


class LinkInviteeCommand(_InviteeCommand):
    """Says which ticket holder an invitee is, when they bought under another email or name."""

    async def execute(self, invitee_id: int, body: InviteeLinkRequest) -> InviteeResponse:
        invitee = await self._repo.find_invitee(invitee_id)
        if invitee is None:
            raise NotFound("Invitee not found")
        if body.attendee_id is not None:
            edition = await self._directory.find_edition(invitee.edition_id)
            attendees = await load_attendees(edition, self._catalog, self._assignment_repo) if edition else []
            if all(attendee.id != body.attendee_id for attendee in attendees):
                raise BusinessRuleViolation("Ce billet n'est pas un billet de cette édition")
            other = await self._repo.find_by_linked_attendee(invitee.edition_id, body.attendee_id)
            if other is not None and other.id != invitee.id:
                raise StateConflict(f"Ce billet est déjà lié à {other.full_name or other.email}")
        invitee.linked_attendee_id = body.attendee_id
        return await self._response(invitee)


class SetNotHoldersCommand(_InviteeCommand):
    """Says that some ticket holders are not this invitee, so that the page stops asking."""

    async def execute(self, invitee_id: int, body: InviteeNotHoldersRequest) -> InviteeResponse:
        invitee = await self._repo.find_invitee(invitee_id)
        if invitee is None:
            raise NotFound("Invitee not found")
        invitee.is_not(body.attendee_ids)
        return await self._response(invitee)


class DeleteInviteeCommand:
    def __init__(self, repo: InviteeRepository):
        self._repo = repo

    async def execute(self, invitee_id: int) -> None:
        if not await self._repo.delete_invitee(invitee_id):
            raise NotFound("Invitee not found")


class DeleteEditionInviteesCommand:
    """Empties the invite list of an edition (e.g. some time after the event)."""

    def __init__(self, directory: EditionDirectory, repo: InviteeRepository):
        self._directory = directory
        self._repo = repo

    async def execute(self, edition_id: int) -> int:
        if await self._directory.find_edition(edition_id) is None:
            raise NotFound("Edition not found")
        return await self._repo.delete_invitees(edition_id)


# ── Waiting list ──────────────────────────────────────────
def _wanted_ids(invitees: list[Invitee], body: InviteeIdsRequest) -> list[int]:
    """The requested ids, once each. Refused when one is not an invitee of the edition."""
    known = {invitee.id for invitee in invitees}
    wanted = list(dict.fromkeys(body.invitee_ids))
    if any(invitee_id not in known for invitee_id in wanted):
        raise BusinessRuleViolation("Certains invités ne sont pas sur la liste de cette édition")
    return wanted


class DeleteInviteesCommand:
    """Takes several invitees of one edition off the list. One unknown id and nothing is deleted."""

    def __init__(self, directory: EditionDirectory, repo: InviteeRepository):
        self._directory = directory
        self._repo = repo

    async def execute(self, edition_id: int, body: InviteeIdsRequest) -> int:
        if await self._directory.find_edition(edition_id) is None:
            raise NotFound("Edition not found")
        wanted = _wanted_ids(await self._repo.get_invitees(edition_id), body)
        return await self._repo.delete_invitees_by_id(wanted)


class _InviteesStateCommand(_InviteeCommand, ABC):
    """Changes several invitees of one edition together (the waiting-list rules live in the `Invitee`
    methods). Ids of another edition, or unknown, are refused: nothing is changed."""

    async def execute(self, edition_id: int, body: InviteeIdsRequest) -> InviteesChangedResponse:
        edition = await self._directory.find_edition(edition_id)
        if edition is None:
            raise NotFound("Edition not found")
        invitees = await self._repo.get_invitees(edition_id)
        by_id = {invitee.id: invitee for invitee in invitees}
        wanted = _wanted_ids(invitees, body)
        attendees = await load_attendees(edition, self._catalog, self._assignment_repo)
        matching = match_invitees(invitees, attendees)
        now = utc_now()
        changed = []
        for invitee_id in wanted:
            invitee = by_id[invitee_id]
            match = matching.match_of(invitee_id)
            if self._apply(invitee, match.has_ticket if match else False, now, body):
                changed.append(invitee)
        await self._repo.save_invitees(changed)
        return InviteesChangedResponse(changed=len(changed))

    @abstractmethod
    def _apply(
        self, invitee: Invitee, has_ticket: bool, now: datetime.datetime, body: InviteeIdsRequest
    ) -> bool: ...


class JoinWaitlistCommand(_InviteesStateCommand):
    """Puts invitees without a ticket at the end of the waiting list; those already on it keep their place."""

    def _apply(self, invitee, has_ticket, now, body) -> bool:
        return invitee.join_waitlist(now, has_ticket)


class LeaveWaitlistCommand(_InviteesStateCommand):
    def _apply(self, invitee, has_ticket, now, body) -> bool:
        return invitee.leave_waitlist()


class MarkOfferedCommand(_InviteesStateCommand):
    """Records that a place was offered to these invitees (usually right after emailing them the link)."""

    def _apply(self, invitee, has_ticket, now, body) -> bool:
        return invitee.mark_offered(now)


class SetDeclinedCommand(_InviteesStateCommand):
    """Records that invitees cannot come (or takes it back). They then receive no campaign of the edition."""

    def _apply(self, invitee, has_ticket, now, body) -> bool:
        assert isinstance(body, InviteesDeclinedRequest)
        return invitee.decline(now) if body.declined else invitee.undecline()


class SetGroupCommand(_InviteesStateCommand):
    """Moves invitees to a group, or out of any group when it is empty."""

    def _apply(self, invitee, has_ticket, now, body) -> bool:
        assert isinstance(body, InviteesGroupRequest)
        group = body.group.strip()
        if invitee.group == group:
            return False
        invitee.group = group
        return True
