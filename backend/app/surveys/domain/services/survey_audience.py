from abc import ABC, abstractmethod

from app.shared.domain.models.ticketing import TicketHolder


class SurveyAudience(ABC):
    """Who may answer a survey: the ticket holders of the survey's occurrence."""

    @abstractmethod
    async def list_holders(self, occurrence_id: int, order_id: int | None = None) -> list[TicketHolder]:
        """Ticket holders of the occurrence (of one order when given), deduplicated."""
