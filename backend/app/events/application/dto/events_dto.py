import datetime

from pydantic import BaseModel, Field

from app.events.domain.models.event import Event, Occurrence
from app.shared.application.money import Money, PositiveOrZeroMoney


# ── Inbound ───────────────────────────────────────────────
class EventRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    emoji: str = Field(min_length=1, max_length=16)


class CreateOccurrenceRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    date: datetime.date


class UpdateOccurrenceRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    date: datetime.date
    helloasso_slugs: list[str] = []
    attendance_limit: int = Field(default=0, ge=0)
    ticket_price: PositiveOrZeroMoney = Field(default=0, validate_default=True)
    budget_security_margin_percent: int = Field(default=10, ge=0, le=100)


class OccurrenceHelloAssoRequest(BaseModel):
    helloasso_slugs: list[str]


# ── Outbound ──────────────────────────────────────────────
class EventResponse(BaseModel):
    id: int
    name: str
    emoji: str


class OccurrenceResponse(BaseModel):
    id: int
    event_id: int
    name: str
    date: datetime.date
    helloasso_slugs: list[str]
    attendance_limit: int
    ticket_price: Money
    budget_security_margin_percent: int
    is_deleted: bool


def to_event_response(event: Event) -> EventResponse:
    return EventResponse(id=event.id, name=event.name, emoji=event.emoji)


def to_occurrence_response(occurrence: Occurrence) -> OccurrenceResponse:
    return OccurrenceResponse(
        id=occurrence.id,
        event_id=occurrence.event_id,
        name=occurrence.name,
        date=occurrence.date,
        helloasso_slugs=occurrence.helloasso_slugs,
        attendance_limit=occurrence.attendance_limit,
        ticket_price=occurrence.ticket_price,
        budget_security_margin_percent=occurrence.budget_security_margin_percent,
        is_deleted=occurrence.is_deleted,
    )
