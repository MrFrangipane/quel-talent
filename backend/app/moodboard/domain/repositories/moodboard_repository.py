from abc import ABC, abstractmethod
from collections.abc import Mapping

from app.moodboard.domain.models.moodboard_item import Content, Frame, MoodboardItem


class MoodboardRepository(ABC):
    @abstractmethod
    async def get_items(self, edition_id: int) -> list[MoodboardItem]:
        """Items of an edition, from the oldest to the latest."""

    @abstractmethod
    async def find_item_by_id(self, item_id: int) -> MoodboardItem | None:
        """Return an item by id."""

    @abstractmethod
    async def add_item(self, item: MoodboardItem) -> MoodboardItem:
        """Insert."""

    @abstractmethod
    async def save_frames(self, frames: Mapping[int, Frame]) -> None:
        """Move items, by id."""

    @abstractmethod
    async def save_content(self, item_id: int, content: Content) -> None:
        """Replace what an item shows."""

    @abstractmethod
    async def delete_item(self, item_id: int) -> None:
        """Delete an item's row."""
