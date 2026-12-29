import re

DARK_TEXT = "#18181b"
LIGHT_TEXT = "#ffffff"
_HEX = re.compile(r"#[0-9a-fA-F]{6}")
# Enough for bold or large text (WCAG AA), which is what is written on a team's or a button's color.
READABLE_CONTRAST = 3
READABLE_TEXT_CONTRAST = 4.5  # for a text of normal size


def _luminance(color: str) -> float:
    channels = (int(color[i : i + 2], 16) / 255 for i in (1, 3, 5))
    red, green, blue = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast(one: str, other: str) -> float:
    """WCAG contrast of two `#rrggbb` colors: 1 (the same) to 21 (black on white)."""
    darker, lighter = sorted((_luminance(one), _luminance(other)))
    return (lighter + 0.05) / (darker + 0.05)


def readable_on(background: str) -> str:
    """The text color for a background: white, unless it would be hard to read."""
    if not _HEX.fullmatch(background) or contrast(LIGHT_TEXT, background) >= READABLE_CONTRAST:
        return LIGHT_TEXT
    return DARK_TEXT
