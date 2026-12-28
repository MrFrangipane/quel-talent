from abc import ABC, abstractmethod

from app.mailing.domain.models.recipient import Audience, AudienceOccurrence


class MailAudience(ABC):
    """Who a campaign can reach: the contacts of an occurrence, invitees and ticket holders (ticketing)."""

    @abstractmethod
    async def load_occurrence(self, occurrence_id: int) -> AudienceOccurrence | None:
        """The occurrence with its content and teams, without the contacts."""

    @abstractmethod
    async def load(self, occurrence_id: int) -> Audience | None:
        """The occurrence and its contacts, holders with their team and options. None when the occurrence does
        not exist or was deleted."""
