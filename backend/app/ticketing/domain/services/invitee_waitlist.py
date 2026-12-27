"""Where an invitee stands: ticket, waiting list, offer, or cannot come. Computed from the invitee's dates
and whether they have a ticket (HelloAsso stays the source of truth for tickets: never store it)."""

from enum import StrEnum

from app.ticketing.domain.models.invitee import Invitee


class InviteeState(StrEnum):
    TICKET_DECLINED = "ticket_declined"  # still holds a ticket but cannot come: refund it in HelloAsso
    TICKET = "ticket"
    DECLINED = "declined"
    OFFERED = "offered"  # a place was offered, no ticket yet
    WAITLISTED = "waitlisted"
    INVITED = "invited"  # invited, no ticket, not on the waiting list


# On the waiting list, in the order of `waitlist_positions`.
WAITING_STATES = frozenset({InviteeState.WAITLISTED, InviteeState.OFFERED})


def invitee_state(invitee: Invitee, has_ticket: bool) -> InviteeState:
    """The first that applies: a ticket (with or without "cannot come"), "cannot come", an offer, the
    waiting list, otherwise invited. Buying a ticket needs no action: it wins over the waiting list."""
    if has_ticket:
        return InviteeState.TICKET_DECLINED if invitee.declined_at else InviteeState.TICKET
    if invitee.declined_at:
        return InviteeState.DECLINED
    if invitee.offered_at:
        return InviteeState.OFFERED
    if invitee.waitlisted_at:
        return InviteeState.WAITLISTED
    return InviteeState.INVITED


def waitlist_positions(states: list[tuple[Invitee, InviteeState]]) -> dict[int, int]:
    """Invitee id → position (from 1) among those waiting or offered, by date joined, then id. Someone
    offered a place without having joined the list has no position."""
    waiting = [
        invitee
        for invitee, state in states
        if state in WAITING_STATES and invitee.waitlisted_at is not None and invitee.id is not None
    ]
    waiting.sort(key=lambda invitee: (invitee.waitlisted_at, invitee.id))
    return {invitee.id: position for position, invitee in enumerate(waiting, start=1) if invitee.id}
