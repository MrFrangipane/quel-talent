from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, Field

from app.moodboard.domain.models.moodboard_item import (
    Frame,
    ImageContent,
    MoodboardItem,
    RectangleContent,
    TextContent,
    TextSize,
)
from app.moodboard.domain.services.images import ImageSize


class MoodboardItemKind(StrEnum):
    IMAGE = "image"
    RECTANGLE = "rectangle"
    TEXT = "text"


class MoodboardItemResponse(BaseModel):
    """Only the fields of its kind are filled."""

    id: int
    x: float
    y: float
    width: float
    height: float
    kind: MoodboardItemKind
    small_url: str | None = None  # image
    large_url: str | None = None  # image
    color: str | None = None  # rectangle
    text: str | None = None  # text
    text_size: TextSize | None = None  # text


class FrameRequest(BaseModel):
    x: float
    y: float
    width: float
    height: float

    def to_domain(self) -> Frame:
        return Frame(x=self.x, y=self.y, width=self.width, height=self.height)


class MoodboardFrameRequest(FrameRequest):
    id: int


class MoodboardFramesRequest(BaseModel):
    """Items that were moved, together."""

    items: Annotated[list[MoodboardFrameRequest], Field(min_length=1, max_length=2000)]


class MoodboardItemsRequest(BaseModel):
    """Items that are deleted or restored, together."""

    ids: Annotated[set[int], Field(min_length=1, max_length=2000)]


class MoodboardColorRequest(BaseModel):
    color: str

    def to_domain(self) -> RectangleContent:
        return RectangleContent(color=self.color.lower())


class MoodboardTextRequest(BaseModel):
    text: str
    text_size: TextSize

    def to_domain(self) -> TextContent:
        return TextContent(text=self.text, size=self.text_size)


class NewMoodboardRectangleRequest(MoodboardColorRequest):
    frame: FrameRequest


class NewMoodboardTextRequest(MoodboardTextRequest):
    frame: FrameRequest


def to_item_response(item: MoodboardItem) -> MoodboardItemResponse:
    frame = item.frame
    place = {"id": item.id, "x": frame.x, "y": frame.y, "width": frame.width, "height": frame.height}
    match item.content:
        case ImageContent(token=token):
            # Only the app shows them, not the emails: no need for the address of the server.
            base = f"/api/v1/public/moodboard-images/{token}"
            return MoodboardItemResponse(
                **place,
                kind=MoodboardItemKind.IMAGE,
                small_url=f"{base}/{ImageSize.SMALL}",
                large_url=f"{base}/{ImageSize.LARGE}",
            )
        case RectangleContent(color=color):
            return MoodboardItemResponse(**place, kind=MoodboardItemKind.RECTANGLE, color=color)
        case TextContent(text=text, size=size):
            return MoodboardItemResponse(**place, kind=MoodboardItemKind.TEXT, text=text, text_size=size)
