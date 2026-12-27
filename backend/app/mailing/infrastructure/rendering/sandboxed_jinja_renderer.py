from collections.abc import Collection, Mapping
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, StrictUndefined, TemplateError, TemplateSyntaxError, meta
from jinja2.sandbox import SandboxedEnvironment
from markupsafe import Markup

from app.mailing.domain.services.html_to_text import html_to_text
from app.mailing.domain.services.mail_renderer import MailRenderer, MailRenderingError, RenderedMail

LAYOUT_TEMPLATE = "layout.html"


class SandboxedJinjaRenderer(MailRenderer):
    """User templates run in Jinja's sandbox (no access to Python internals) with strict variables (a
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

    def check(self, subject: str, body_html: str, allowed_variables: Collection[str]) -> list[str]:
        problems: list[str] = []
        for part, source, environment in (
            ("Objet", subject, self._subject_environment),
            ("Contenu", body_html, self._body_environment),
        ):
            try:
                used = meta.find_undeclared_variables(environment.parse(source))
            except TemplateSyntaxError as error:
                problems.append(f"{part}, ligne {error.lineno} : {error.message}")
                continue
            problems += [
                f"{part} : variable inconnue « {name} »" for name in sorted(used - set(allowed_variables))
            ]
        return problems

    def render(
        self,
        subject: str,
        body_html: str,
        variables: Mapping[str, Any],
        unsubscribe_url: str = "",
    ) -> RenderedMail:
        try:
            rendered_subject = self._subject_environment.from_string(subject).render(variables)
            body = self._body_environment.from_string(body_html).render(variables)
        except TemplateError as error:
            raise MailRenderingError(f"Modèle invalide : {error.message or error}") from error
        html = self._layout_environment.get_template(LAYOUT_TEMPLATE).render(
            **self._layout_variables,
            subject=rendered_subject,
            body=Markup(body),
            unsubscribe_url=unsubscribe_url,
        )
        one_line_subject = " ".join(rendered_subject.split())
        return RenderedMail(
            subject=f"{self._subject_prefix}{one_line_subject}", html=html, text=html_to_text(html)
        )
