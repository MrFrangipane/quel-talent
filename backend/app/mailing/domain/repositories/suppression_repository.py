from abc import ABC, abstractmethod

from app.mailing.domain.models.suppression import MailSuppression


class MailSuppressionRepository(ABC):
    """Emails that receive no campaign (unsubscribed, or added by an admin), across editions."""

    @abstractmethod
    async def find_suppressed(self, emails: set[str]) -> set[str]:
        """Those of these (normalized) emails that are suppressed."""

    @abstractmethod
    async def get_suppressions(self) -> list[MailSuppression]:
        """Every suppressed email, the most recent first."""

    @abstractmethod
    async def add_suppression(self, suppression: MailSuppression) -> bool:
        """False when the email was already suppressed (left as it was)."""

    @abstractmethod
    async def remove_suppression(self, email: str) -> bool:
        """False when the email was not suppressed."""
