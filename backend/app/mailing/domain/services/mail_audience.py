from abc import ABC, abstractmethod

from app.mailing.domain.models.recipient import Audience, AudienceEdition


class MailAudience(ABC):
    """Who a campaign can reach: the contacts of an edition, invitees and ticket holders (ticketing)."""

    @abstractmethod
    async def load_edition(self, edition_id: int) -> AudienceEdition | None:
        """The edition with its content and teams, without the contacts."""

    @abstractmethod
    async def load(self, edition_id: int) -> Audience | None:
        """The edition and its contacts, holders with their team and options. None when the edition does
        not exist or was deleted."""
