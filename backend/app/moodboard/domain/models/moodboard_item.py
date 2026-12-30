import math
import re
import secrets
from dataclasses import dataclass
from enum import StrEnum

from app.shared.domain.errors import BusinessRuleViolation

MAX_COORDINATE = 1_000_000
MIN_SIDE = 10
MAX_SIDE = 20_000
MAX_TEXT = 2000
_COLOR = re.compile(r"#[0-9a-f]{6}")


@dataclass(frozen=True)
class Frame:
    """Where something is on the canvas: its top left corner and its size, in pixels at 100 %."""

    x: float
    y: float
    width: float
    height: float

    def __post_init__(self) -> None:
        values = (self.x, self.y, self.width, self.height)
        if (
            not all(math.isfinite(value) for value in values)
            or max(abs(self.x), abs(self.y)) > MAX_COORDINATE
            or not all(MIN_SIDE <= side <= MAX_SIDE for side in (self.width, self.height))
        ):
            raise BusinessRuleViolation("Position ou taille impossible sur le moodboard")


class TextSize(StrEnum):
    SMALL = "small"
    MEDIUM = "medium"
    LARGE = "large"


@dataclass(frozen=True)
class ImageContent:
    """Its files never change; the token makes their address impossible to guess."""

    token: str


@dataclass(frozen=True)
class RectangleContent:
    """A coloured area. It carries what is on it, which only depends on where things are: nothing to store."""

    color: str  # #rrggbb

    def __post_init__(self) -> None:
        if not _COLOR.fullmatch(self.color):
            raise BusinessRuleViolation("Couleur invalide")


@dataclass(frozen=True)
class TextContent:
    text: str
    size: TextSize

    def __post_init__(self) -> None:
        if not self.text.strip():
            raise BusinessRuleViolation("Le texte est vide")
        if len(self.text) > MAX_TEXT:
            raise BusinessRuleViolation(f"Texte trop long (maximum {MAX_TEXT} caractères)")


Content = ImageContent | RectangleContent | TextContent


@dataclass
class MoodboardItem:
    """Something on the moodboard of an edition. From the bottom to the top: rectangles, images, texts."""

    edition_id: int
    frame: Frame
    content: Content
    id: int | None = None


def new_image_token() -> str:
    return secrets.token_urlsafe(16)
