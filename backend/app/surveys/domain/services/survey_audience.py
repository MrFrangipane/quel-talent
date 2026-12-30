from abc import ABC, abstractmethod

from app.shared.domain.models.ticketing import TicketHolder


class SurveyAudience(ABC):
    """Who may answer a survey: the ticket holders of the survey's edition."""

    @abstractmethod
    async def edition_exists(self, edition_id: int) -> bool:
        """Whether a survey can be attached to this edition."""

    @abstractmethod
    async def list_holders(self, edition_id: int, order_id: int | None = None) -> list[TicketHolder]:
        """Ticket holders of the edition (of one order when given), deduplicated."""
