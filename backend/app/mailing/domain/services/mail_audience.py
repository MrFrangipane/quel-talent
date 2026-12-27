from abc import ABC, abstractmethod

from app.mailing.domain.models.recipient import Audience


class MailAudience(ABC):
    """Who a campaign can reach: the attendees of an occurrence (ticketing context)."""

    @abstractmethod
    async def load(self, occurrence_id: int) -> Audience | None:
        """The occurrence and its attendees with their team and options. None when the occurrence does
        not exist or was deleted."""
