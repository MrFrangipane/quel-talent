from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class TicketedEdition:
    id: int
    event_name: str
    edition_name: str
    helloasso_slugs: list[str]


class EditionDirectory(ABC):
    """Anti-corruption port onto the events context."""

    @abstractmethod
    async def find_edition(self, edition_id: int) -> TicketedEdition | None:
        """Return the edition with its ticketing platform slugs."""
