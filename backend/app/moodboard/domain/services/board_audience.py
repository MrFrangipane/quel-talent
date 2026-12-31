from abc import ABC, abstractmethod
from collections.abc import Collection, Mapping

from app.moodboard.domain.models.moodboard_item import Content, Frame, MoodboardItem


class BoardAudience(ABC):
    """The others who have the moodboard open. They are told once the change is really saved, and
    never if it is not."""

    @abstractmethod
    def items_added(self, edition_id: int, items: Collection[MoodboardItem]) -> None:
        """New, or restored."""

    @abstractmethod
    def items_moved(self, edition_id: int, frames: Mapping[int, Frame]) -> None: ...

    @abstractmethod
    def item_changed(self, edition_id: int, item_id: int, content: Content) -> None: ...

    @abstractmethod
    def items_deleted(self, edition_id: int, item_ids: Collection[int]) -> None: ...
