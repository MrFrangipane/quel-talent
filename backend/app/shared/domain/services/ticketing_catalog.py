from abc import ABC, abstractmethod

from app.shared.domain.models.ticketing import TicketedEvent, TicketHolder, TicketPayment


class TicketingCatalog(ABC):
    """Port onto the external ticketing platform (HelloAsso). Shared by the ticketing and surveys contexts."""

    @abstractmethod
    async def list_events(self) -> list[TicketedEvent]:
        """Every enabled ticketed event."""

    async def get_event(self, slug: str) -> TicketedEvent | None:
        return next((event for event in await self.list_events() if event.slug == slug), None)

    @abstractmethod
    async def list_payments(self, slug: str) -> list[TicketPayment]:
        """Every ticket of every order of the event, sorted by date."""

    @abstractmethod
    async def list_ticket_holders(self, slug: str, order_id: int | None = None) -> list[TicketHolder]:
        """Holders of paid or gifted tickets, optionally restricted to one order, sorted by name."""
