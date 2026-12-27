from abc import ABC, abstractmethod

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
    async def save_template(self, template: MailTemplate) -> MailTemplate:
        """Insert or update. Sets `updated_at`."""

    @abstractmethod
    async def delete_template(self, template_id: int) -> bool:
        """Delete a template. False when it does not exist."""
