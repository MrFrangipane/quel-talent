"""Which invitees bought a ticket, and which ticket holder each of them is.

HelloAsso gives the buyer's email, not the holder's: someone who buys three tickets gives all three the same
email. So an invitee *has a ticket* as soon as one was bought with their email, but *is* a given holder only
when that can be told for sure (see `match_invitees`)."""

import unicodedata
from dataclasses import dataclass, field
from enum import StrEnum

from app.ticketing.domain.models.attendee import Attendee
from app.ticketing.domain.models.invitee import Invitee, normalize_email
from app.ticketing.domain.services.invitee_waitlist import InviteeState, invitee_state, waitlist_positions


@dataclass(frozen=True)
class InviteeMatch:
    invitee: Invitee
    has_ticket: bool
    person: Attendee | None  # the holder who is this invitee, when it can be told
    tickets: list[Attendee] = field(default_factory=list)  # bought with the invitee's email (or linked)

    @property
    def is_linked_by_hand(self) -> bool:
        return self.person is not None and self.person.id == self.invitee.linked_attendee_id


class CheckReason(StrEnum):
    BOUGHT_SEVERAL = "bought_several"  # bought several tickets, and none can be told to be theirs
    SAME_NAME = "same_name"  # has no ticket, but someone else bought one in that name


@dataclass(frozen=True)
class InviteeCheck:
    """A question only a person can answer: which of these holders, if any, is the invitee?"""

    invitee: Invitee
    reason: CheckReason
    candidates: list[Attendee]


@dataclass(frozen=True)
class InviteeMatching:
    invitees: list[InviteeMatch]
    uninvited: list[Attendee]  # holders that are nobody's person
    buyer_by_attendee: dict[str, int] = field(default_factory=dict)  # holder id → invitee id who bought it

    def match_of(self, invitee_id: int) -> InviteeMatch | None:
        return next((m for m in self.invitees if m.invitee.id == invitee_id), None)

    def checks(self) -> list[InviteeCheck]:
        """The matches worth asking about. Nothing is matched on a name alone: it may be a namesake."""
        checks = []
        for match in self.invitees:
            invitee = match.invitee
            if match.person is not None or invitee.declined_at is not None:
                continue
            if match.has_ticket:
                reason = CheckReason.BOUGHT_SEVERAL
                candidates = [ticket for ticket in match.tickets if ticket in self.uninvited]
            else:
                reason = CheckReason.SAME_NAME
                candidates = [
                    holder
                    for holder in self.uninvited
                    if invitee.full_name
                    and same_name(holder.name, holder.surname, invitee.first_name, invitee.last_name)
                ]
            candidates = [c for c in candidates if c.id not in invitee.other_attendee_ids]
            if candidates:
                checks.append(InviteeCheck(invitee, reason, candidates))
        return checks

    def states(self) -> dict[int, tuple["InviteeState", int | None]]:
        """Invitee id → their state and waiting-list position (None when not on the list)."""
        pairs = [(m.invitee, invitee_state(m.invitee, m.has_ticket)) for m in self.invitees]
        positions = waitlist_positions(pairs)
        return {
            invitee.id: (state, positions.get(invitee.id))
            for invitee, state in pairs
            if invitee.id is not None
        }


def same_name(first_a: str, last_a: str, first_b: str, last_b: str) -> bool:
    """Case and accents ignored: "Zoé  Lefèvre" is "zoe lefevre"."""
    return _plain(f"{first_a} {last_a}") == _plain(f"{first_b} {last_b}")


def _plain(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    return " ".join("".join(c for c in decomposed if not unicodedata.combining(c)).lower().split())


def match_invitees(invitees: list[Invitee], attendees: list[Attendee]) -> InviteeMatching:
    """An invitee has a ticket when one was bought with their email, or when an admin linked them to a
    current holder. They *are* one holder when, in order:

    1. an admin linked them to it (`linked_attendee_id`);
    2. exactly one ticket was bought with their email (the last one left of several proves nothing: it is
       asked about, see `InviteeMatching.checks`);
    3. exactly one of the tickets bought with their email has the same first and last name.

    A holder linked by hand to an invitee is never matched automatically to another one. Holders that are
    nobody's person are `uninvited`: they bought with another email, or are the friends of a buyer."""
    by_id = {attendee.id: attendee for attendee in attendees}
    by_email: dict[str, list[Attendee]] = {}
    for attendee in attendees:
        by_email.setdefault(normalize_email(attendee.email), []).append(attendee)
    linked = {i.linked_attendee_id for i in invitees if i.linked_attendee_id in by_id}

    matches: list[InviteeMatch] = []
    people: set[str] = set()
    buyer_by_attendee: dict[str, int] = {}
    for invitee in invitees:
        bought = by_email.get(normalize_email(invitee.email), [])
        for ticket in bought:
            if invitee.id is not None:
                buyer_by_attendee[ticket.id] = invitee.id
        person = by_id.get(invitee.linked_attendee_id) if invitee.linked_attendee_id else None
        if person is None:
            candidates = [t for t in bought if t.id not in linked]
            if len(bought) == 1 and candidates:
                person = candidates[0]
            else:
                named = [
                    t
                    for t in candidates
                    if same_name(t.name, t.surname, invitee.first_name, invitee.last_name)
                ]
                person = named[0] if len(named) == 1 else None
        tickets = list(bought)
        if person is not None and person not in tickets:
            tickets.insert(0, person)
        if person is not None:
            people.add(person.id)
        matches.append(InviteeMatch(invitee, has_ticket=bool(tickets), person=person, tickets=tickets))

    uninvited = [attendee for attendee in attendees if attendee.id not in people]
    return InviteeMatching(matches, uninvited, buyer_by_attendee)
