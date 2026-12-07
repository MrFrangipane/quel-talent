import html
from html.entities import codepoint2name
from html.parser import HTMLParser


def apply_pseudo_markdown(text: str) -> str:
    """`**bold**` → <b>bold</b>, `__italic__` → <i>italic</i>; unclosed markers are closed at the end."""
    delimiters = {"**": ("<b>", "</b>"), "__": ("<i>", "</i>")}
    result: list[str] = []
    opened: list[str] = []
    index = 0
    while index < len(text):
        delimiter = text[index : index + 2]
        if delimiter in delimiters:
            opening, closing = delimiters[delimiter]
            if opened and opened[-1] == delimiter:
                result.append(closing)
                opened.pop()
            else:
                result.append(opening)
                opened.append(delimiter)
            index += 2
            continue
        result.append(text[index])
        index += 1
    while opened:
        result.append(delimiters[opened.pop()][1])
    return "".join(result)


class _TextOnlyHtmlEscaper(HTMLParser):
    """Keeps tags as they are; escapes text nodes into entities and applies pseudo-markdown to them."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.parts: list[str] = []

    @staticmethod
    def _attributes(attrs: list[tuple[str, str | None]]) -> str:
        return "".join(
            f' {name}="{html.escape(value, quote=True)}"' if value is not None else f" {name}"
            for name, value in attrs
        )

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.parts.append(f"<{tag}{self._attributes(attrs)}>")

    def handle_endtag(self, tag: str) -> None:
        self.parts.append(f"</{tag}>")

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.parts.append(f"<{tag}{self._attributes(attrs)} />")

    def handle_data(self, data: str) -> None:
        escaped = "".join(
            f"&{codepoint2name[ord(char)]};"
            if ord(char) in codepoint2name
            else char.encode("ascii", "xmlcharrefreplace").decode("ascii")
            for char in data
        )
        self.parts.append(apply_pseudo_markdown(escaped))

    def handle_entityref(self, name: str) -> None:
        self.parts.append(f"&{name};")

    def handle_charref(self, name: str) -> None:
        self.parts.append(f"&#{name};")


def format_html_text_nodes(value: str) -> str:
    parser = _TextOnlyHtmlEscaper()
    parser.feed(value)
    parser.close()
    return "".join(parser.parts)
