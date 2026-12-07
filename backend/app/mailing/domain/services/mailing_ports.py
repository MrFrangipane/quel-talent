from abc import ABC, abstractmethod
from typing import Any

from app.mailing.domain.models.mailing import EmailAuthor, EmailTemplate


class SubscriberDirectory(ABC):
    """Mailing list contacts (Brevo)."""

    @abstractmethod
    async def list_subscribers(self) -> list[str]:
        """Emails of every subscribed contact."""

    @abstractmethod
    async def subscribe(self, email: str) -> bool:
        """Add a contact. Returns False when it already existed."""


class MailSender(ABC):
    @abstractmethod
    async def send(self, author: EmailAuthor, recipient: str, subject: str, html: str, text: str) -> None:
        """Send one email. Raises on failure."""


class TemplateSource(ABC):
    @abstractmethod
    def find_template(self, name: str) -> EmailTemplate | None:
        """Return a template by name."""


class StringTemplateEngine(ABC):
    @abstractmethod
    def render(self, template: str, variables: dict[str, Any]) -> str:
        """Render a template string."""
