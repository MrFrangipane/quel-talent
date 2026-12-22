import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any

from jinja2 import Template

from app.mailing.domain.models.mailing import EmailAuthor, EmailTemplate
from app.mailing.domain.services.mailing_ports import (
    MailSender,
    StringTemplateEngine,
    SubscriberDirectory,
    TemplateSource,
)

_logger = logging.getLogger(__name__)


class FolderTemplateSource(TemplateSource):
    """`<name>.html` + `<name>.txt` in a folder; the subject is the template name."""

    def __init__(self, folder: Path):
        self._folder = folder

    def find_template(self, name: str) -> EmailTemplate | None:
        html_path = self._folder / f"{name}.html"
        text_path = self._folder / f"{name}.txt"
        if not html_path.is_file() or not text_path.is_file():
            return None
        return EmailTemplate(
            name=name,
            subject=name,
            html_body=html_path.read_text(encoding="utf-8"),
            text_body=text_path.read_text(encoding="utf-8"),
        )


class JinjaStringTemplateEngine(StringTemplateEngine):
    def render(self, template: str, variables: dict[str, Any]) -> str:
        return Template(template).render(**variables)


class DryRunSubscriberDirectory(SubscriberDirectory):
    """Never adds a contact. The real directory is only opened (read-only) to list the subscribers, so a
    dry run with explicit recipients needs no API key."""

    def __init__(self, open_directory: Callable[[], SubscriberDirectory]):
        self._open_directory = open_directory

    async def list_subscribers(self) -> list[str]:
        return await self._open_directory().list_subscribers()

    async def subscribe(self, email: str) -> bool:
        _logger.info("Dry run: %s not added to the contacts", email)
        return True


class DryRunMailSender(MailSender):
    """Writes each email to `<folder>/<recipient>.html` instead of sending it."""

    def __init__(self, folder: Path):
        self._folder = folder

    async def send(self, author: EmailAuthor, recipient: str, subject: str, html: str, text: str) -> None:
        self._folder.mkdir(parents=True, exist_ok=True)
        path = self._folder / f"{recipient.replace('@', '_')}.html"
        path.write_text(
            f"<!-- From: {author.name} <{author.email}> | Subject: {subject} -->\n{html}", encoding="utf-8"
        )
        _logger.info("Dry run: email to %s written to %s", recipient, path)
