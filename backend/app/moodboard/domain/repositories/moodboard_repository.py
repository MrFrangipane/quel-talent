from abc import ABC, abstractmethod
from collections.abc import Collection, Mapping
from datetime import datetime

from app.moodboard.domain.models.moodboard_item import Content, Frame, MoodboardItem


class MoodboardRepository(ABC):
    @abstractmethod
    async def get_items(self, edition_id: int, *, deleted: bool = False) -> list[MoodboardItem]:
        """Items of an edition, from the oldest to the latest. Or those that were deleted."""

    @abstractmethod
    async def find_item_by_id(self, item_id: int) -> MoodboardItem | None:
        """Return an item by id, unless it was deleted."""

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
    async def set_deleted_at(self, item_ids: Collection[int], moment: datetime | None) -> None:
        """Delete items, which can still be restored; or restore them, with None."""

    @abstractmethod
    async def get_items_deleted_before(self, moment: datetime) -> list[MoodboardItem]:
        """Those of every edition."""

    @abstractmethod
    async def purge_items(self, item_ids: Collection[int]) -> None:
        """Delete their rows, for good."""
