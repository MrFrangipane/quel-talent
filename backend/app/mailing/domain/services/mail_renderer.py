from abc import ABC, abstractmethod
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from typing import Any

from app.mailing.domain.models.content_sheet import MissingValue
from app.mailing.domain.models.mail_style import MailStyle
from app.shared.domain.errors import BusinessRuleViolation


@dataclass(frozen=True)
class RenderedMail:
    subject: str
    html: str
    text: str
    missing: tuple[MissingValue, ...] = ()  # what it writes that nobody filled in


class MailRenderingError(BusinessRuleViolation):
    """A template cannot be rendered for a recipient (unknown variable, missing value, forbidden access)."""


class MailRenderer(ABC):
    """Turns a template written by a user (subject + MJML email with `{{ variables }}`) into an email."""

    @abstractmethod
    def check(self, subject: str, body_mjml: str, allowed_variables: Collection[str]) -> list[str]:
        """Problems that stop the template from being saved: syntax errors (Jinja or MJML) and
        variables or fields not in `allowed_variables` (dotted names, e.g. `team` and `team.name`; the
        fields of a variable listed without any are not checked).
        Empty when valid."""

    @abstractmethod
    def render(
        self,
        subject: str,
        body_mjml: str,
        variables: Mapping[str, Any],
        unsubscribe_url: str = "",
        style: MailStyle = MailStyle(),
    ) -> RenderedMail:
        """The complete email: subject, the template's email followed by the unsubscribe footer, plain-text
        version, and the empty values it wrote. `style` is what the template does not say itself.
        Raises `MailRenderingError`."""
