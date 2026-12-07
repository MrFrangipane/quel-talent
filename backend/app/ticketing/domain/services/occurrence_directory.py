from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class TicketedOccurrence:
    id: int
    event_name: str
    occurrence_name: str
    helloasso_slugs: list[str]


class OccurrenceDirectory(ABC):
    """Anti-corruption port onto the events context."""

    @abstractmethod
    async def find_occurrence(self, occurrence_id: int) -> TicketedOccurrence | None:
        """Return the occurrence with its ticketing platform slugs."""
