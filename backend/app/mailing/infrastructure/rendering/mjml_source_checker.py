"""What `mrml` accepts silently: a misspelled tag or attribute, an unusable value, a text outside any block.
The email would only look wrong, so these are reported, with their line, before the template is saved."""

import re
from difflib import get_close_matches
from html.parser import HTMLParser

import mrml

# Stands for a Jinja value, unknown until the email is written for someone.
_VALUE = "\ue000"
_JINJA = re.compile(r"\{#.*?#\}|\{%.*?%\}|\{\{.*?\}\}", re.DOTALL)

_CONTENT = {
    "mj-text", "mj-button", "mj-image", "mj-divider", "mj-spacer", "mj-table", "mj-social", "mj-raw",
}  # fmt: skip
_ROOT = ""  # outside of everything
_BODY = "mj-body"
_CHILDREN: dict[str, set[str]] = {
    _ROOT: {"mjml", "mj-head", _BODY},
    "mjml": {"mj-head", _BODY},
    "mj-head": {"mj-attributes", "mj-breakpoint", "mj-preview", "mj-style", "mj-title"},
    _BODY: {"mj-section", "mj-wrapper", "mj-hero", "mj-raw"},
    "mj-wrapper": {"mj-section", "mj-hero", "mj-raw"},
    "mj-section": {"mj-column", "mj-group", "mj-raw"},
    "mj-group": {"mj-column", "mj-raw"},
    "mj-column": _CONTENT,
    "mj-hero": _CONTENT,
    "mj-social": {"mj-social-element", "mj-raw"},
}
# These hold HTML; the others hold nothing (`mj-image`, `mj-divider`, `mj-spacer`).
_HTML_HOLDERS = {
    "mj-text", "mj-button", "mj-table", "mj-raw", "mj-social-element", "mj-preview", "mj-style", "mj-title",
}  # fmt: skip
_DEFAULTS = "mj-attributes"  # `<mj-text color="…" />` there gives every text a color
_VOID_HTML = {
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr",
}  # fmt: skip


def _length(*units: str) -> str:
    return rf"-?\d+(\.\d+)?({'|'.join(units)})|0"


_ANY = r".*"
_COLOR = r"#([0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8})|[a-z]+|(rgb|hsl)a?\([^)]*\)"
_PX = _length("px")
_PX_PERCENT = _length("px", "%")
_ONE_TO_FOUR = rf"({_PX_PERCENT})(\s+({_PX_PERCENT})){{0,3}}"
_ALIGN = "left|center|right"
_VERTICAL = "top|middle|bottom"

_PADDING = {"padding": _ONE_TO_FOUR} | {
    f"padding-{side}": _PX_PERCENT for side in ("top", "right", "bottom", "left")
}
_BORDER = {name: _ANY for name in ("border", "border-top", "border-right", "border-bottom", "border-left")}
_FONT = {
    "color": _COLOR,
    "font-family": _ANY,
    "font-size": _PX,
    "font-style": _ANY,
    "font-weight": _ANY,
    "line-height": _length("px", "%") + r"|\d+(\.\d+)?",
    "letter-spacing": _length("px", "em"),
    "text-decoration": _ANY,
    "text-transform": _ANY,
}
_LINK = {"href": _ANY, "rel": _ANY, "target": _ANY, "title": _ANY, "name": _ANY}
_BLOCK = {"container-background-color": _COLOR} | _PADDING
_SECTION = (
    _PADDING
    | _BORDER
    | {
        "background-color": _COLOR,
        "background-url": _ANY,
        "background-repeat": "repeat|no-repeat",
        "background-size": _ANY,
        "background-position": _ANY,
        "border-radius": _ONE_TO_FOUR,
        "direction": "ltr|rtl",
        "full-width": "full-width|false",
        "text-align": _ALIGN,
    }
)

# From the documentation of MJML 4, as patterns the whole value must match.
_ATTRIBUTES: dict[str, dict[str, str]] = {
    "mj-section": _SECTION,
    "mj-wrapper": _SECTION,
    "mj-group": {
        "background-color": _COLOR,
        "direction": "ltr|rtl",
        "vertical-align": _VERTICAL,
        "width": _PX_PERCENT,
    },
    "mj-column": _PADDING
    | _BORDER
    | {f"inner-{name}": _ANY for name in _BORDER}
    | {
        "background-color": _COLOR,
        "inner-background-color": _COLOR,
        "border-radius": _ONE_TO_FOUR,
        "inner-border-radius": _ONE_TO_FOUR,
        "direction": "ltr|rtl",
        "vertical-align": _VERTICAL,
        "width": _PX_PERCENT,
    },
    "mj-hero": _BLOCK
    | {
        "mode": "fixed-height|fluid-height",
        "height": _PX_PERCENT,
        "background-color": _COLOR,
        "background-url": _ANY,
        "background-width": _PX_PERCENT,
        "background-height": _PX_PERCENT,
        "background-position": _ANY,
        "border-radius": _ONE_TO_FOUR,
        "inner-background-color": _COLOR,
        "vertical-align": _VERTICAL,
    },
    "mj-text": _BLOCK | _FONT | {"align": _ALIGN + "|justify", "height": _PX_PERCENT},
    "mj-button": _BLOCK
    | _BORDER
    | _FONT
    | _LINK
    | {
        "align": _ALIGN,
        "background-color": _COLOR,
        "border-radius": _ONE_TO_FOUR,
        "height": _PX_PERCENT,
        "inner-padding": _ONE_TO_FOUR,
        "text-align": _ALIGN,
        "vertical-align": _VERTICAL,
        "width": _PX_PERCENT,
    },
    "mj-image": _BLOCK
    | _BORDER
    | _LINK
    | {
        "align": _ALIGN,
        "alt": _ANY,
        "border-radius": _ONE_TO_FOUR,
        "fluid-on-mobile": "true|false",
        "font-size": _PX,
        "height": _PX + "|auto",
        "max-height": _PX_PERCENT,
        "sizes": _ANY,
        "src": _ANY,
        "srcset": _ANY,
        "usemap": _ANY,
        "width": _PX,
    },
    "mj-divider": _BLOCK
    | {
        "align": _ALIGN,
        "border-color": _COLOR,
        "border-style": _ANY,
        "border-width": _PX,
        "width": _PX_PERCENT,
    },
    "mj-spacer": _BLOCK | {"height": _PX_PERCENT},
    "mj-table": _BLOCK
    | _FONT
    | {
        "align": _ALIGN,
        "border": _ANY,
        "cellpadding": r"\d+",
        "cellspacing": r"\d+",
        "role": "none|presentation",
        "table-layout": "auto|fixed|initial|inherit",
        "width": _PX_PERCENT,
    },
    "mj-social": _BLOCK
    | _FONT
    | {
        "align": _ALIGN,
        "border-radius": _PX,
        "icon-height": _PX_PERCENT,
        "icon-padding": _ONE_TO_FOUR,
        "icon-size": _PX_PERCENT,
        "inner-padding": _ONE_TO_FOUR,
        "mode": "horizontal|vertical",
        "table-layout": "auto|fixed",
        "text-padding": _ONE_TO_FOUR,
    },
    "mj-social-element": _PADDING
    | _FONT
    | _LINK
    | {
        "align": _ALIGN,
        "alt": _ANY,
        "background-color": _COLOR,
        "border-radius": _PX,
        "icon-height": _PX_PERCENT,
        "icon-padding": _ONE_TO_FOUR,
        "icon-size": _PX_PERCENT,
        "src": _ANY,
        "text-padding": _ONE_TO_FOUR,
        "vertical-align": _VERTICAL,
    },
    "mj-raw": {},
    "mjml": {"lang": _ANY, "dir": "ltr|rtl|auto"},
    "mj-head": {},
    _BODY: {"background-color": _COLOR, "width": _PX},
    _DEFAULTS: {},
    "mj-breakpoint": {"width": _PX},
    "mj-preview": {},
    "mj-style": {"inline": "inline"},
    "mj-title": {},
}
_ANYTHING = {name: _ANY for attributes in _ATTRIBUTES.values() for name in attributes}
_ATTRIBUTES |= {"mj-all": _ANYTHING, "mj-class": _ANYTHING | {"name": _ANY}}
_CHILDREN[_DEFAULTS] = {"mj-all", "mj-class", *_CONTENT, *_CHILDREN[_BODY], "mj-column", "mj-group"}


def check_mjml(source: str) -> list[str]:
    """Problems of a template's email, in the order of its lines (`ligne 3 : …`). Jinja conditions are
    ignored, so a tag opened in a condition must be closed in the same one."""
    without_jinja = _JINJA.sub(_blank, source)
    checker = _MjmlChecker()
    checker.feed(without_jinja)
    checker.close()
    checker.finish()
    if checker.problems:
        return [f"ligne {line} : {problem}" for line, problem in sorted(checker.problems, key=lambda p: p[0])]
    return _compilation_problem(without_jinja)


def _blank(match: re.Match[str]) -> str:
    """A value becomes a mark, a condition nothing; the lines stay the same."""
    mark = _VALUE if match[0].startswith("{{") else ""
    return mark + "\n" * match[0].count("\n")


def _compilation_problem(source: str) -> list[str]:
    """What the checker does not see, e.g. an attribute without quotes."""
    before, after = ("", "") if re.search(r"<mjml\b", source) else ("<mjml>", "</mjml>")
    try:
        mrml.to_html(before + source + after)
    except OSError as error:
        problem = "MJML illisible : vérifiez les guillemets des attributs et la fermeture des balises"
        position = re.search(r"position (\d+)", str(error))
        if position is None:
            return [problem]
        read = source.encode()[: max(0, int(position[1]) - len(before))]
        return [f"ligne {read.count(b'\n') + 1} : {problem}"]
    return []


def _suggestion(name: str, known: set[str], shape: str) -> str:
    close = get_close_matches(name, sorted(known), n=1, cutoff=0.7)
    return f", vouliez-vous écrire {shape.format(close[0])} ?" if close else ""


class _MjmlChecker(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.problems: list[tuple[int, str]] = []
        self._open: list[tuple[str, int]] = []  # tag, line
        self._bodies = 0

    @property
    def _parent(self) -> str:
        return self._open[-1][0] if self._open else _ROOT

    def _report(self, problem: str, line: int | None = None) -> None:
        self.problems.append((line or self.getpos()[0], problem))

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._check_tag(tag, attrs)
        if tag not in _VOID_HTML:
            self._open.append((tag, self.getpos()[0]))

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._check_tag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        if tag in _VOID_HTML:
            return
        if tag not in (name for name, _ in self._open):
            self._report(f"</{tag}> ne ferme aucune balise")
            return
        while True:
            name, line = self._open.pop()
            if name == tag:
                return
            self._report(f"<{name}> n'est pas fermée", line)

    def handle_data(self, data: str) -> None:
        parent = self._parent
        if data.strip() and (parent in _CHILDREN or parent in _ATTRIBUTES) and parent not in _HTML_HOLDERS:
            leading = data[: len(data) - len(data.lstrip())]
            self._report(
                "texte hors d'un bloc : placez-le dans <mj-text>", self.getpos()[0] + leading.count("\n")
            )

    def finish(self) -> None:
        for name, line in self._open:
            self._report(f"<{name}> n'est pas fermée", line)
        if not self._bodies and not self.problems:
            self._report("l'email doit être dans <mj-body>…</mj-body>", 1)

    def _check_tag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.startswith("mj") and tag not in _ATTRIBUTES:
            self._report(f"balise inconnue <{tag}>" + _suggestion(tag, set(_ATTRIBUTES), "<{}>"))
            return
        self._check_place(tag)
        if tag == _BODY:
            self._bodies += 1
            if self._bodies > 1:
                self._report("un email n'a qu'un seul <mj-body>")
        if tag in _ATTRIBUTES:
            self._check_attributes(tag, attrs)

    def _check_place(self, tag: str) -> None:
        parent = self._parent
        if parent in _CHILDREN:
            if tag in _CHILDREN[parent]:
                return
            if tag not in _ATTRIBUTES:
                self._report(f"<{tag}> doit être dans un bloc <mj-text>")
                return
        elif tag not in _ATTRIBUTES:
            return  # HTML in a block that holds some, or inside other HTML
        elif parent.startswith("mj") and parent not in _ATTRIBUTES:
            return  # the unknown parent is already reported
        allowed = [
            f"<{name}>"
            for name, children in _CHILDREN.items()
            if tag in children and name not in (_ROOT, _DEFAULTS)
        ]
        if parent == _ROOT and tag in _CHILDREN[_BODY]:
            allowed = [f"<{_BODY}>"]
        self._report(
            f"<{tag}> doit être dans {' ou '.join(allowed)}"
            if allowed and len(allowed) <= 3
            else f"<{tag}> ne peut pas être dans <{parent}>"
        )

    def _check_attributes(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        known = _ATTRIBUTES[tag] | {"css-class": _ANY, "mj-class": _ANY}
        for name, value in attrs:
            if _VALUE in name:
                continue
            if name not in known:
                self._report(
                    f"attribut inconnu « {name} » sur <{tag}>" + _suggestion(name, set(known), "« {} »")
                )
            elif value is None:
                self._report(f"« {name} » n'a pas de valeur sur <{tag}>")
            elif (
                value.strip()
                and _VALUE not in value
                and not re.fullmatch(known[name], value.strip(), re.IGNORECASE | re.DOTALL)
            ):
                self._report(f"valeur « {value} » non valable pour « {name} » sur <{tag}>")
