from abc import ABC, abstractmethod

from app.mailing.domain.models.mail_style import MailStyle


class MailStyleRepository(ABC):
    @abstractmethod
    async def get_style(self) -> MailStyle:
        """The style of every email; the app's own until one is saved."""

    @abstractmethod
    async def save_style(self, style: MailStyle) -> None:
        """Replace it."""
