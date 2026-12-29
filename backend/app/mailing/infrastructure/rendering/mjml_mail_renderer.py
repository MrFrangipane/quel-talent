import re
from collections.abc import Collection, Mapping
from contextvars import ContextVar
from pathlib import Path
from typing import Any

import mrml
from jinja2 import (
    Environment,
    FileSystemLoader,
    StrictUndefined,
    TemplateError,
    TemplateSyntaxError,
    meta,
)
from jinja2.sandbox import SandboxedEnvironment
from markupsafe import escape

from app.mailing.domain.models.colors import readable_on
from app.mailing.domain.models.content_sheet import EmptyField, MissingValue
from app.mailing.domain.models.mail_style import MailStyle
from app.mailing.domain.services.html_to_text import html_to_text
from app.mailing.domain.services.mail_renderer import MailRenderer, MailRenderingError, RenderedMail
from app.mailing.infrastructure.rendering.mjml_source_checker import check_mjml
from app.mailing.infrastructure.rendering.rich_text import rich_text_to_html, rich_text_to_plain
from app.mailing.infrastructure.rendering.template_fields import unknown_fields

FOOTER_TEMPLATE = "footer.mjml"
STYLE_TEMPLATE = "style.mjml"
_BODY_END = "</mj-body>"
_ROOT_TAG = re.compile(r"</?mjml\b[^>]*>")
_EMPTY_HEAD = re.compile(r"<mj-head\b[^>]*/>")
_HEAD_START = re.compile(r"<mj-head\b[^>]*>")
_BODY_START = re.compile(r"<mj-body\b(?![^>]*\bbackground-color\s*=)")

# The empty values written by the email being rendered.
_missing: ContextVar[dict[MissingValue, None] | None] = ContextVar("missing_mail_values", default=None)


def _noting_empty(format_value):
    """What Jinja calls on each value it writes: a value tested by `if` or replaced by `or` is not one."""

    def finalize(value: object) -> object:
        missing = _missing.get()
        if isinstance(value, EmptyField) and missing is not None:
            missing[value.missing] = None
        return format_value(value)

    return finalize


def _readable(color: str) -> str:
    """`{{ team.color|readable }}`: black or white, whichever can be read on this color."""
    return readable_on(color) if color else color


class MjmlMailRenderer(MailRenderer):
    """Jinja first, then MJML: a condition or a loop can hold whole sections.

    User templates run in Jinja's sandbox (no access to Python internals) with strict variables (an unknown
    name is an error, never a blank). The default styles and the unsubscribe footer are files of the app,
    trusted: they are rendered by a normal environment and added to every email."""

    def __init__(self, resources_folder: Path, subject_prefix: str = ""):
        self._subject_environment = SandboxedEnvironment(
            undefined=StrictUndefined, autoescape=False, finalize=_noting_empty(rich_text_to_plain)
        )
        self._body_environment = SandboxedEnvironment(
            undefined=StrictUndefined, autoescape=True, finalize=_noting_empty(rich_text_to_html)
        )
        for environment in (self._subject_environment, self._body_environment):
            environment.filters["readable"] = _readable
        trusted = Environment(
            loader=FileSystemLoader(str(resources_folder)), undefined=StrictUndefined, autoescape=True
        )
        trusted.filters["readable"] = _readable
        self._style = trusted.get_template(STYLE_TEMPLATE)
        self._footer = trusted.get_template(FOOTER_TEMPLATE)
        self._subject_prefix = subject_prefix
        # No `mj-include` (a template reads no file), no web font (each opening would call Google).
        self._parser_options = mrml.ParserOptions(include_loader=mrml.noop_loader())
        self._render_options = mrml.RenderOptions(fonts={})

    def check(self, subject: str, body_mjml: str, allowed_variables: Collection[str]) -> list[str]:
        problems: list[str] = []
        for part, source, environment in (
            ("Objet", subject, self._subject_environment),
            ("Contenu", body_mjml, self._body_environment),
        ):
            try:
                parsed = environment.parse(source)
                used = meta.find_undeclared_variables(parsed)
            except TemplateSyntaxError as error:
                problems.append(f"{part}, ligne {error.lineno} : {error.message}")
                continue
            problems += [
                f"{part} : variable inconnue « {name} »" for name in sorted(used - set(allowed_variables))
            ]
            problems += [f"{part}, {problem}" for problem in unknown_fields(parsed, allowed_variables)]
            if part == "Contenu":
                problems += [f"{part}, {problem}" for problem in check_mjml(source)]
        return problems

    def render(
        self,
        subject: str,
        body_mjml: str,
        variables: Mapping[str, Any],
        unsubscribe_url: str = "",
        style: MailStyle = MailStyle(),
    ) -> RenderedMail:
        missing: dict[MissingValue, None] = {}
        noting = _missing.set(missing)
        try:
            rendered_subject = self._subject_environment.from_string(subject).render(variables)
            body = self._body_environment.from_string(body_mjml).render(variables)
        except TemplateError as error:
            raise MailRenderingError(f"Modèle invalide : {error.message or error}") from error
        finally:
            _missing.reset(noting)
        one_line_subject = " ".join(rendered_subject.split())
        mjml = self._complete(body, one_line_subject, unsubscribe_url, style)
        try:
            html = mrml.to_html(mjml, self._parser_options, self._render_options).content
        except OSError as error:
            # Checked when saved: only what Jinja writes for this person can still break it.
            raise MailRenderingError(f"Modèle invalide : MJML illisible ({error})") from error
        return RenderedMail(
            subject=f"{self._subject_prefix}{one_line_subject}",
            html=html,
            text=html_to_text(html),
            missing=tuple(missing),
        )

    def _complete(self, email: str, subject: str, unsubscribe_url: str, style: MailStyle) -> str:
        """The email of the template with the default styles, its footer, a title and its language."""
        content, end, after = _ROOT_TAG.sub("", email).rpartition(_BODY_END)
        if not end:
            raise MailRenderingError("Modèle invalide : il manque <mj-body>…</mj-body>")
        # First in the template's own head: MJML reads a single head, where the last value given wins.
        added = self._style.render(style=style)
        if "<mj-title" not in content:
            added += f"<mj-title>{escape(subject)}</mj-title>"
        content = _EMPTY_HEAD.sub("", content)
        if head := _HEAD_START.search(content):
            content = content[: head.end()] + added + content[head.end() :]
        else:
            content = f"<mj-head>{added}</mj-head>{content}"
        # MJML has no default for this one.
        content = _BODY_START.sub(f'<mj-body background-color="{style.background_color}"', content, count=1)
        footer = self._footer.render(unsubscribe_url=unsubscribe_url)
        return f'<mjml lang="fr">{content}{footer}{end}{after}</mjml>'
