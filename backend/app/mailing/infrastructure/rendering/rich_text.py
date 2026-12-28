import re

from markupsafe import Markup, escape

from app.mailing.domain.models.content_sheet import RichText

_MARKS = re.compile(r"\*\*(.+?)\*\*|__(.+?)__")


def _format(text: str) -> str:
    """Bold and italic of an already escaped text. A mark without its pair stays as typed, so the tags
    are always well nested."""

    def tag(match: re.Match[str]) -> str:
        bold, italic = match.groups()
        return f"<strong>{_format(bold)}</strong>" if bold else f"<em>{_format(italic)}</em>"

    return _MARKS.sub(tag, text)


def _strip(text: str) -> str:
    return _MARKS.sub(lambda match: _strip(match[1] or match[2]), text)


def rich_text_to_html(value: object) -> object:
    """For the values a template writes: a `RichText` becomes safe HTML, anything else is left as it is.
    Lines are separated by `<br />`, not paragraphs: the value may be written inside one."""
    if not isinstance(value, RichText):
        return value
    return Markup("<br />".join(_format(line) for line in str(escape(str(value))).splitlines()))


def rich_text_to_plain(value: object) -> object:
    """The same for a subject: no tags, and no marks either."""
    return _strip(str(value)) if isinstance(value, RichText) else value
