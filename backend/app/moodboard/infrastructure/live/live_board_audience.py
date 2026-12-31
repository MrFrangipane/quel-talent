from collections.abc import Collection, Mapping

from pydantic import BaseModel
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession

from app.moodboard.application.dto.live_dto import (
    AddedEvent,
    ChangedEvent,
    DeletedEvent,
    MovedEvent,
    MovedItem,
)
from app.moodboard.application.dto.moodboard_dto import to_item_response
from app.moodboard.domain.models.moodboard_item import (
    Content,
    Frame,
    MoodboardItem,
    RectangleContent,
    TextContent,
)
from app.moodboard.domain.services.board_audience import BoardAudience
from app.moodboard.infrastructure.live.live_boards import LiveBoards


class LiveBoardAudience(BoardAudience):
    """Tells the open moodboards when the transaction is committed, but not the page the change comes from: it
    already shows it."""

    def __init__(self, boards: LiveBoards, session: AsyncSession, page: str | None):
        self._boards = boards
        self._session = session
        self._page = page

    def items_added(self, edition_id: int, items: Collection[MoodboardItem]) -> None:
        self._tell(edition_id, AddedEvent(items=[to_item_response(item) for item in items]))

    def items_moved(self, edition_id: int, frames: Mapping[int, Frame]) -> None:
        moved = [
            MovedItem(id=item_id, x=frame.x, y=frame.y, width=frame.width, height=frame.height)
            for item_id, frame in frames.items()
        ]
        self._tell(edition_id, MovedEvent(items=moved))

    def item_changed(self, edition_id: int, item_id: int, content: Content) -> None:
        match content:
            case RectangleContent(color=color):
                self._tell(edition_id, ChangedEvent(id=item_id, color=color))
            case TextContent(text=text, size=size):
                self._tell(edition_id, ChangedEvent(id=item_id, text=text, text_size=size))

    def items_deleted(self, edition_id: int, item_ids: Collection[int]) -> None:
        self._tell(edition_id, DeletedEvent(ids=sorted(item_ids)))

    def _tell(self, edition_id: int, message: BaseModel) -> None:
        def committed(_: object) -> None:
            self._boards.tell(edition_id, message, but_page=self._page)

        event.listen(self._session.sync_session, "after_commit", committed, once=True)
