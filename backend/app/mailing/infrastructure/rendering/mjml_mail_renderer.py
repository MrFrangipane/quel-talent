from collections.abc import Collection, Mapping
from pathlib import Path
from typing import Any

import mrml
from jinja2 import Environment, FileSystemLoader, StrictUndefined, TemplateError, TemplateSyntaxError, meta
from jinja2.sandbox import SandboxedEnvironment
from markupsafe import Markup

from app.mailing.domain.services.html_to_text import html_to_text
from app.mailing.domain.services.mail_renderer import MailRenderer, MailRenderingError, RenderedMail
from app.mailing.infrastructure.rendering.mjml_source_checker import check_mjml

LAYOUT_TEMPLATE = "layout.mjml"


class MjmlMailRenderer(MailRenderer):
    """Jinja first, then MJML: a condition or a loop can hold whole sections.

    User templates run in Jinja's sandbox (no access to Python internals) with strict variables (a
    missing value is an error, never a blank). The layout is a file of the app, trusted: it is rendered
    by a normal environment and receives the body already rendered."""

    def __init__(self, layout_folder: Path, layout_variables: Mapping[str, Any], subject_prefix: str = ""):
        self._subject_environment = SandboxedEnvironment(undefined=StrictUndefined, autoescape=False)
        self._body_environment = SandboxedEnvironment(undefined=StrictUndefined, autoescape=True)
        self._layout_environment = Environment(
            loader=FileSystemLoader(str(layout_folder)), undefined=StrictUndefined, autoescape=True
        )
        self._layout_variables = dict(layout_variables)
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
                used = meta.find_undeclared_variables(environment.parse(source))
            except TemplateSyntaxError as error:
                problems.append(f"{part}, ligne {error.lineno} : {error.message}")
                continue
            problems += [
                f"{part} : variable inconnue « {name} »" for name in sorted(used - set(allowed_variables))
            ]
            if part == "Contenu":
                problems += [f"{part}, {problem}" for problem in check_mjml(source)]
        return problems

    def render(
        self,
        subject: str,
        body_mjml: str,
        variables: Mapping[str, Any],
        unsubscribe_url: str = "",
    ) -> RenderedMail:
        try:
            rendered_subject = self._subject_environment.from_string(subject).render(variables)
            body = self._body_environment.from_string(body_mjml).render(variables)
        except TemplateError as error:
            raise MailRenderingError(f"Modèle invalide : {error.message or error}") from error
        mjml = self._layout_environment.get_template(LAYOUT_TEMPLATE).render(
            **self._layout_variables,
            subject=rendered_subject,
            body=Markup(body),
            unsubscribe_url=unsubscribe_url,
        )
        try:
            html = mrml.to_html(mjml, self._parser_options, self._render_options).content
        except OSError as error:
            # Checked when saved: only what Jinja writes for this person can still break it.
            raise MailRenderingError(f"Modèle invalide : MJML illisible ({error})") from error
        one_line_subject = " ".join(rendered_subject.split())
        return RenderedMail(
            subject=f"{self._subject_prefix}{one_line_subject}", html=html, text=html_to_text(html)
        )
