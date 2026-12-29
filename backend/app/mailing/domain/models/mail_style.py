from dataclasses import dataclass, replace
from enum import StrEnum

from app.mailing.domain.models.colors import DARK_TEXT, READABLE_TEXT_CONTRAST, contrast, readable_on


class MailFont(StrEnum):
    """Fonts already on most devices: many mail apps ignore the others."""

    HELVETICA = "Helvetica"
    VERDANA = "Verdana"
    TREBUCHET = "Trebuchet MS"
    GEORGIA = "Georgia"
    TIMES = "Times New Roman"
    COURIER = "Courier New"

    @property
    def stack(self) -> str:
        """As written in CSS, with what replaces a missing font."""
        return f"{self.value}, {_FALLBACKS.get(self, 'Arial, sans-serif')}"


_FALLBACKS = {MailFont.GEORGIA: "serif", MailFont.TIMES: "serif", MailFont.COURIER: "monospace"}


@dataclass(frozen=True)
class MailStyle:
    """How emails look where neither the template nor the edition says otherwise. Set by an admin for every
    edition; these values until then."""

    font: MailFont = MailFont.HELVETICA
    text_size: int = 15  # pixels
    color: str = "#db2777"  # buttons, lines
    background_color: str = "#ffffff"
    text_color: str = DARK_TEXT

    def with_colors(self, color: str, background_color: str, text_color: str) -> "MailStyle":
        """With the colors an edition chose; empty ones change nothing. On a background of its own, the
        default text color gives way to black or white if it would be hard to read."""
        background = background_color or self.background_color
        text = text_color or self.text_color
        if not text_color and background_color and contrast(text, background) < READABLE_TEXT_CONTRAST:
            text = readable_on(background)
        return replace(self, color=color or self.color, background_color=background, text_color=text)
