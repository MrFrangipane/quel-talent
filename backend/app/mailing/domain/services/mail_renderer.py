from abc import ABC, abstractmethod
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from typing import Any

from app.shared.domain.errors import BusinessRuleViolation


@dataclass(frozen=True)
class RenderedMail:
    subject: str
    html: str
    text: str


class MailRenderingError(BusinessRuleViolation):
    """A template cannot be rendered for a recipient (unknown variable, missing value, forbidden access)."""


class MailRenderer(ABC):
    """Turns a template written by a user (subject + MJML body with `{{ variables }}`) into an email."""

    @abstractmethod
    def check(self, subject: str, body_mjml: str, allowed_variables: Collection[str]) -> list[str]:
        """Problems that stop the template from being saved: syntax errors (Jinja or MJML) and
        variables not in `allowed_variables` (top-level names, e.g. `team` for `{{ team.name }}`).
        Empty when valid."""

    @abstractmethod
    def render(
        self,
        subject: str,
        body_mjml: str,
        variables: Mapping[str, Any],
        unsubscribe_url: str = "",
    ) -> RenderedMail:
        """The complete email: subject, body inside the common layout (with the unsubscribe link when
        given), plain-text version. Raises `MailRenderingError`."""
