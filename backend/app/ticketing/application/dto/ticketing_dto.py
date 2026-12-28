import datetime
from typing import Self

from pydantic import BaseModel, Field, model_validator

from app.content.application.dto.content_dto import Color, ContentRequest, ContentResponse
from app.shared.domain.models.ticketing import TicketedEvent
from app.ticketing.domain.models.attendee import Attendee, OptionSales, Team, TicketSales
from app.ticketing.domain.models.invitee import Invitee
from app.ticketing.domain.services.invitee_matching import CheckReason, InviteeMatch, InviteeMatching
from app.ticketing.domain.services.invitee_waitlist import InviteeState


# ── Inbound ───────────────────────────────────────────────
class AttendeeAssignmentRequest(BaseModel):
    is_staff: bool
    team_id: int | None = None


class BulkAssignmentRequest(BaseModel):
    """One change applied to several attendees. What is left out stays as it is for each of them."""

    attendee_ids: list[str] = Field(min_length=1)
    team_id: int | None = None
    remove_from_team: bool = False
    is_staff: bool | None = None

    @model_validator(mode="after")
    def _one_clear_change(self) -> Self:
        if self.team_id is not None and self.remove_from_team:
            raise ValueError("team_id and remove_from_team are mutually exclusive")
        if self.team_id is None and not self.remove_from_team and self.is_staff is None:
            raise ValueError("Nothing to change")
        return self


class TeamRequest(ContentRequest):
    color: Color


# ── Outbound ──────────────────────────────────────────────
class AttendeeResponse(BaseModel):
    id: str
    email: str
    name: str
    surname: str
    paid_options: list[str]
    is_staff: bool
    team_id: int | None
    order_id: int  # the same for tickets bought together


class TeamResponse(ContentResponse):
    id: int
    headcount: int


class TicketOptionResponse(BaseModel):
    id: int
    title: str
    price: float


class TicketedEventResponse(BaseModel):
    slug: str
    title: str
    url: str
    start_date: datetime.datetime
    end_date: datetime.datetime
    banner_url: str | None
    options: list[TicketOptionResponse]


class TicketSalesResponse(BaseModel):
    labels: list[str]
    values: list[int]
    tickets_sold: int
    total_amount: float
    total_patron: float
    total_options: float


class OptionSalesResponse(BaseModel):
    option_id: int
    title: str
    price: float
    count: int


def to_attendee_response(attendee: Attendee) -> AttendeeResponse:
    return AttendeeResponse(
        id=attendee.id,
        email=attendee.email,
        name=attendee.name,
        surname=attendee.surname,
        paid_options=attendee.paid_options,
        is_staff=attendee.is_staff,
        team_id=attendee.team_id,
        order_id=attendee.order_id,
    )


def to_team_response(team: Team, headcount: int) -> TeamResponse:
    return TeamResponse(**vars(team), headcount=headcount)


def to_ticketed_event_response(event: TicketedEvent) -> TicketedEventResponse:
    return TicketedEventResponse(
        slug=event.slug,
        title=event.title,
        url=event.url,
        start_date=event.start_date,
        end_date=event.end_date,
        banner_url=event.banner_url,
        options=[TicketOptionResponse(id=o.id, title=o.title, price=o.price) for o in event.options],
    )


def to_sales_response(sales: TicketSales) -> TicketSalesResponse:
    return TicketSalesResponse(
        labels=sales.labels,
        values=sales.values,
        tickets_sold=sales.tickets_sold,
        total_amount=sales.total_amount,
        total_patron=sales.total_patron,
        total_options=sales.total_options,
    )


def to_option_sales_response(sales: OptionSales) -> OptionSalesResponse:
    return OptionSalesResponse(
        option_id=sales.option_id, title=sales.title, price=sales.price, count=sales.count
    )


# ── Invitees ──────────────────────────────────────────────
class InviteeImportRequest(BaseModel):
    """One person per line: `email`, `email;first name;last name` or `first name;last name;email`."""

    text: str = Field(max_length=500_000)
    group: str = Field(default="", max_length=64)  # the pass or origin, e.g. "Vague 1"


class InviteHoldersRequest(BaseModel):
    """Ticket holders nobody invited, to add to the invite list (each linked to their own ticket)."""

    attendee_ids: list[str] = Field(min_length=1, max_length=5000)
    group: str = Field(default="", max_length=64)


class InviteeUpdateRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    first_name: str = Field(default="", max_length=255)
    last_name: str = Field(default="", max_length=255)


class InviteeLinkRequest(BaseModel):
    """The ticket holder who is this invitee (bought under another email or name); null to unlink."""

    attendee_id: str | None = Field(default=None, max_length=64)


class InviteeNotHoldersRequest(BaseModel):
    """Ticket holders who are not this invitee: they are no longer suggested."""

    attendee_ids: list[str] = Field(min_length=1, max_length=500)


class InviteeIdsRequest(BaseModel):
    """Invitees of the occurrence in the URL, to change together."""

    invitee_ids: list[int] = Field(min_length=1, max_length=5000)


class InviteesDeclinedRequest(InviteeIdsRequest):
    declined: bool  # false takes back a "cannot come"


class InviteesGroupRequest(InviteeIdsRequest):
    group: str = Field(max_length=64)  # empty takes them out of their group


class InviteesChangedResponse(BaseModel):
    changed: int  # the others were already in that state


class RejectedLineResponse(BaseModel):
    line: int
    text: str
    reason: str


class InviteeImportResponse(BaseModel):
    added: int
    already_invited: int  # left unchanged
    rejected: list[RejectedLineResponse]


class InviteHoldersResponse(BaseModel):
    added: int
    # Already someone's ticket, no longer a ticket, or bought with an email already on the list (a friend's
    # ticket: link that invitee to it by hand instead).
    skipped: int


class InviteeTicketResponse(BaseModel):
    attendee_id: str
    full_name: str
    team_id: int | None
    is_staff: bool


class InviteeResponse(BaseModel):
    id: int
    email: str
    first_name: str
    last_name: str
    group: str
    added_at: datetime.datetime | None
    added_by_email: str
    has_ticket: bool
    person_attendee_id: str | None  # the holder who is this invitee, when it can be told
    linked_by_hand: bool
    tickets: list[InviteeTicketResponse]  # bought with the invitee's email (or linked by hand)
    state: InviteeState
    waitlist_position: int | None  # from 1, when waiting or offered after joining the list
    waitlisted_at: datetime.datetime | None
    offered_at: datetime.datetime | None
    declined_at: datetime.datetime | None


class UninvitedHolderResponse(BaseModel):
    """A ticket holder who is nobody on the invite list."""

    attendee_id: str
    full_name: str
    email: str  # the buyer's email
    team_id: int | None
    bought_by_invitee_id: int | None  # an invitee bought this ticket (for a friend)


class InviteeCheckResponse(BaseModel):
    """Which of these tickets, if any, is the invitee's? Answered with the link, or "not these holders"."""

    invitee_id: int
    full_name: str
    email: str
    reason: CheckReason
    tickets: list[InviteeTicketResponse]


class InviteesResponse(BaseModel):
    invitees: list[InviteeResponse]
    uninvited_holders: list[UninvitedHolderResponse]
    groups: list[str]
    to_check: list[InviteeCheckResponse]


class InviteesDeletedResponse(BaseModel):
    deleted: int


def to_ticket_response(attendee: Attendee) -> InviteeTicketResponse:
    return InviteeTicketResponse(
        attendee_id=attendee.id,
        full_name=f"{attendee.name} {attendee.surname}".strip(),
        team_id=attendee.team_id,
        is_staff=attendee.is_staff,
    )


def to_invitee_response(match: InviteeMatch, state: InviteeState, position: int | None) -> InviteeResponse:
    invitee = match.invitee
    assert invitee.id is not None
    return InviteeResponse(
        id=invitee.id,
        email=invitee.email,
        first_name=invitee.first_name,
        last_name=invitee.last_name,
        group=invitee.group,
        added_at=invitee.added_at,
        added_by_email=invitee.added_by_email,
        has_ticket=match.has_ticket,
        person_attendee_id=match.person.id if match.person else None,
        linked_by_hand=match.is_linked_by_hand,
        tickets=[to_ticket_response(ticket) for ticket in match.tickets],
        state=state,
        waitlist_position=position,
        waitlisted_at=invitee.waitlisted_at,
        offered_at=invitee.offered_at,
        declined_at=invitee.declined_at,
    )


def to_invitees_response(invitees: list[Invitee], matching: InviteeMatching) -> InviteesResponse:
    states = matching.states()
    return InviteesResponse(
        invitees=[to_invitee_response(match, *states[match.invitee.id or 0]) for match in matching.invitees],
        uninvited_holders=[
            UninvitedHolderResponse(
                attendee_id=attendee.id,
                full_name=f"{attendee.name} {attendee.surname}".strip(),
                email=attendee.email,
                team_id=attendee.team_id,
                bought_by_invitee_id=matching.buyer_by_attendee.get(attendee.id),
            )
            for attendee in matching.uninvited
        ],
        groups=sorted({invitee.group for invitee in invitees if invitee.group}, key=str.lower),
        to_check=[
            InviteeCheckResponse(
                invitee_id=check.invitee.id or 0,
                full_name=check.invitee.full_name,
                email=check.invitee.email,
                reason=check.reason,
                tickets=[to_ticket_response(ticket) for ticket in check.candidates],
            )
            for check in matching.checks()
        ],
    )
