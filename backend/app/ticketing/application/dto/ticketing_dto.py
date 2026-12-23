import datetime
from typing import Self

from pydantic import BaseModel, Field, model_validator

from app.shared.domain.models.ticketing import TicketedEvent
from app.ticketing.domain.models.attendee import Attendee, OptionSales, Team, TicketSales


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


class TeamRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    color: str = Field(pattern=r"^#?[0-9a-fA-F]{6}$")


# ── Outbound ──────────────────────────────────────────────
class AttendeeResponse(BaseModel):
    id: str
    email: str
    name: str
    surname: str
    paid_options: list[str]
    is_staff: bool
    team_id: int | None


class TeamResponse(BaseModel):
    id: int
    occurrence_id: int
    name: str
    color: str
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
    )


def to_team_response(team: Team, headcount: int) -> TeamResponse:
    return TeamResponse(
        id=team.id, occurrence_id=team.occurrence_id, name=team.name, color=team.color, headcount=headcount
    )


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
