"""What goes through the socket of a moodboard. The frontend's side is written by hand:
`moodboard-live-model.ts`."""

from typing import Annotated, Literal

from pydantic import BaseModel, Field, TypeAdapter

from app.moodboard.application.dto.moodboard_dto import MoodboardItemResponse
from app.moodboard.domain.models.moodboard_item import TextSize

Coordinate = Annotated[float, Field(ge=-10_000_000, le=10_000_000, allow_inf_nan=False)]


class LivePoint(BaseModel):
    x: Coordinate
    y: Coordinate


class LiveFrame(LivePoint):
    width: Coordinate
    height: Coordinate


# ── From a browser ────────────────────────────────────────


class HelloMessage(BaseModel):
    """The first one. A browser cannot send headers with a socket, and an address ends up in logs."""

    type: Literal["hello"]
    token: str
    organization: str
    page: str = ""  # see `PAGE_HEADER`


class CursorMessage(BaseModel):
    type: Literal["cursor"]
    at: LivePoint | None  # None: out of the canvas


class HoldMessage(BaseModel):
    type: Literal["hold"]
    hold: int
    ids: Annotated[set[int], Field(min_length=1, max_length=2000)]


class DragMessage(BaseModel):
    """How far all that is held is from its place."""

    type: Literal["drag"]
    hold: int
    by: LivePoint


class ResizeMessage(BaseModel):
    type: Literal["resize"]
    hold: int
    frame: LiveFrame


class ReleaseMessage(BaseModel):
    type: Literal["release"]
    hold: int


ClientMessage = Annotated[
    CursorMessage | HoldMessage | DragMessage | ResizeMessage | ReleaseMessage, Field(discriminator="type")
]
CLIENT_MESSAGE: TypeAdapter[ClientMessage] = TypeAdapter(ClientMessage)


# ── To the browsers ───────────────────────────────────────


class LiveParticipant(BaseModel):
    id: int
    name: str
    color: int


class LiveHold(BaseModel):
    participant: int
    hold: int
    ids: list[int]


class WelcomeEvent(BaseModel):
    """The first answer. `participants` are the others."""

    type: Literal["welcome"] = "welcome"
    participants: list[LiveParticipant]
    holds: list[LiveHold]


class JoinedEvent(BaseModel):
    type: Literal["joined"] = "joined"
    participant: LiveParticipant


class LeftEvent(BaseModel):
    """What they held is free."""

    type: Literal["left"] = "left"
    participant: int


class CursorEvent(BaseModel):
    type: Literal["cursor"] = "cursor"
    participant: int
    at: LivePoint | None


class HeldEvent(LiveHold):
    type: Literal["held"] = "held"


class RefusedEvent(BaseModel):
    """To the one who asked: someone was faster."""

    type: Literal["refused"] = "refused"
    hold: int
    by: int


class DraggedEvent(BaseModel):
    type: Literal["dragged"] = "dragged"
    participant: int
    hold: int
    by: LivePoint


class ResizedEvent(BaseModel):
    type: Literal["resized"] = "resized"
    participant: int
    hold: int
    frame: LiveFrame


class ReleasedEvent(BaseModel):
    type: Literal["released"] = "released"
    participant: int
    hold: int


class AddedEvent(BaseModel):
    type: Literal["added"] = "added"
    items: list[MoodboardItemResponse]


class MovedItem(LiveFrame):
    id: int


class MovedEvent(BaseModel):
    type: Literal["moved"] = "moved"
    items: list[MovedItem]


class ChangedEvent(BaseModel):
    """Only the fields of its kind are filled."""

    type: Literal["changed"] = "changed"
    id: int
    color: str | None = None
    text: str | None = None
    text_size: TextSize | None = None


class DeletedEvent(BaseModel):
    type: Literal["deleted"] = "deleted"
    ids: list[int]
