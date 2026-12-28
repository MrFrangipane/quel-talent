import datetime
from collections.abc import Iterable
from dataclasses import dataclass


def normalize_email(email: str) -> str:
    """How every email is stored and compared: trimmed and lowercased. Gmail dots and `+tags` are kept:
    they may be what the person typed on HelloAsso."""
    return email.strip().lower()


@dataclass
class Invitee:
    """Someone the association invites to an occurrence, before (and whether or not) they buy a ticket.

    `linked_attendee_id` is set by an admin when the person bought under another email or name; otherwise
    tickets are matched by email (see `invitee_matching`). `other_attendee_ids` are ticket holders an
    admin said are someone else, so the question is not asked again.

    Waiting list: `waitlisted_at` (joined the list, sets the order), `offered_at` (last time a place was
    offered) and `declined_at` (said they cannot come). Change them only through the methods below: the
    admin pages and, later, a page for attendees apply the same rules. What the dates mean together, with
    the ticket, is `invitee_waitlist.invitee_state`. Each method returns whether it changed anything."""

    occurrence_id: int
    email: str
    first_name: str = ""
    last_name: str = ""
    group: str = ""
    added_by_email: str = ""
    linked_attendee_id: str | None = None
    other_attendee_ids: frozenset[str] = frozenset()
    added_at: datetime.datetime | None = None
    waitlisted_at: datetime.datetime | None = None
    offered_at: datetime.datetime | None = None
    declined_at: datetime.datetime | None = None
    id: int | None = None

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()

    def is_not(self, attendee_ids: Iterable[str]) -> None:
        """These ticket holders are other people."""
        self.other_attendee_ids = self.other_attendee_ids | frozenset(attendee_ids)

    def join_waitlist(self, now: datetime.datetime, has_ticket: bool) -> bool:
        """Someone with a ticket has no reason to wait. Joining again keeps the first date (and so the
        place); joining also takes back a "cannot come"."""
        if has_ticket:
            return False
        changed = self.declined_at is not None or self.waitlisted_at is None
        self.declined_at = None
        if self.waitlisted_at is None:
            self.waitlisted_at = now
        return changed

    def leave_waitlist(self) -> bool:
        """Off the list, offer forgotten. Joining later puts them at the end."""
        changed = self.waitlisted_at is not None or self.offered_at is not None
        self.waitlisted_at = None
        self.offered_at = None
        return changed

    def mark_offered(self, now: datetime.datetime) -> bool:
        """A place was offered (the HelloAsso link sent): the date is that of the latest offer. Allowed
        without the waiting list, for an offer made directly."""
        self.offered_at = now
        return True

    def decline(self, now: datetime.datetime) -> bool:
        if self.declined_at is not None:
            return False
        self.declined_at = now
        return True

    def undecline(self) -> bool:
        if self.declined_at is None:
            return False
        self.declined_at = None
        return True
