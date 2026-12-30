from abc import ABC, abstractmethod


class EditionDirectory(ABC):
    """What the moodboard needs from the events context."""

    @abstractmethod
    async def edition_exists(self, edition_id: int) -> bool:
        """False when it was deleted too."""
