import datetime

from pydantic import BaseModel, Field

from app.events.domain.models.event import Edition, Event
from app.shared.application.emoji import Emoji


# ── Inbound ───────────────────────────────────────────────
class EventRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    emoji: Emoji


class CreateEditionRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    date: datetime.date


class UpdateEditionRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    date: datetime.date
    helloasso_slugs: list[str] = []
    attendance_limit: int = Field(default=0, ge=0)


class EditionHelloAssoRequest(BaseModel):
    helloasso_slugs: list[str]


# ── Outbound ──────────────────────────────────────────────
class EventResponse(BaseModel):
    id: int
    name: str
    emoji: str


class EditionResponse(BaseModel):
    id: int
    event_id: int
    name: str
    date: datetime.date
    helloasso_slugs: list[str]
    attendance_limit: int
    is_deleted: bool


def to_event_response(event: Event) -> EventResponse:
    return EventResponse(id=event.id, name=event.name, emoji=event.emoji)


def to_edition_response(edition: Edition) -> EditionResponse:
    return EditionResponse(
        id=edition.id,
        event_id=edition.event_id,
        name=edition.name,
        date=edition.date,
        helloasso_slugs=edition.helloasso_slugs,
        attendance_limit=edition.attendance_limit,
        is_deleted=edition.is_deleted,
    )
