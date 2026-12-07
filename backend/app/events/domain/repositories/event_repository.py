from abc import ABC, abstractmethod

from app.events.domain.models.event import Event, Occurrence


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


class OccurrenceRepository(ABC):
    @abstractmethod
    async def get_all_occurrences(self, event_id: int | None, include_deleted: bool) -> list[Occurrence]:
        """Occurrences (of one event when `event_id` is given), most recent first."""

    @abstractmethod
    async def find_occurrence_by_id(self, occurrence_id: int) -> Occurrence | None:
        """Return an occurrence by id."""

    @abstractmethod
    async def find_occurrence_by_name(self, event_id: int, name: str) -> Occurrence | None:
        """Return an occurrence by its natural key (event, name)."""

    @abstractmethod
    async def save_occurrence(self, occurrence: Occurrence) -> Occurrence:
        """Insert or update an occurrence."""
