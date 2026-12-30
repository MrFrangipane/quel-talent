from abc import ABC, abstractmethod

from app.events.domain.models.event import Edition, Event


class EventRepository(ABC):
    @abstractmethod
    async def get_all_events(self) -> list[Event]:
        """Every event, ordered by name."""

    @abstractmethod
    async def find_event_by_id(self, event_id: int) -> Event | None:
        """Return an event by id."""

    @abstractmethod
    async def find_event_by_name(self, name: str) -> Event | None:
        """Return an event by its unique name."""

    @abstractmethod
    async def save_event(self, event: Event) -> Event:
        """Insert or update an event."""


class EditionRepository(ABC):
    @abstractmethod
    async def get_all_editions(self, event_id: int | None, include_deleted: bool) -> list[Edition]:
        """Editions (of one event when `event_id` is given), most recent first."""

    @abstractmethod
    async def find_edition_by_id(self, edition_id: int) -> Edition | None:
        """Return an edition by id."""

    @abstractmethod
    async def find_edition_by_name(self, event_id: int, name: str) -> Edition | None:
        """Return an edition by its natural key (event, name)."""

    @abstractmethod
    async def save_edition(self, edition: Edition) -> Edition:
        """Insert or update an edition."""
