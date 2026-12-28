from abc import ABC, abstractmethod

from app.content.domain.models.content import ContentScope
from app.mailing.domain.models.mail_template import MailTemplate


class MailTemplateRepository(ABC):
    @abstractmethod
    async def get_all_templates(self) -> list[MailTemplate]:
        """Every template, ordered by name."""

    @abstractmethod
    async def find_template_by_id(self, template_id: int) -> MailTemplate | None:
        """Return a template by id."""

    @abstractmethod
    async def find_template_by_name(self, name: str) -> MailTemplate | None:
        """Return a template by its unique name."""

    @abstractmethod
    async def find_template_by_preview_scope(self, scope: ContentScope) -> MailTemplate | None:
        """The template that shows a team's or the edition's content, if one was chosen."""

    @abstractmethod
    async def save_template(self, template: MailTemplate) -> MailTemplate:
        """Insert or update. Sets `updated_at`. Its `preview_scope` is taken from the template that had it."""

    @abstractmethod
    async def delete_template(self, template_id: int) -> bool:
        """Delete a template. False when it does not exist."""
