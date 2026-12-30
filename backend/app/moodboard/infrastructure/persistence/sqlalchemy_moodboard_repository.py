from collections.abc import Collection, Mapping
from datetime import datetime
from typing import Any

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.moodboard.domain.models.moodboard_item import (
    Content,
    Frame,
    ImageContent,
    MoodboardItem,
    RectangleContent,
    TextContent,
    TextSize,
)
from app.moodboard.domain.repositories.moodboard_repository import MoodboardRepository
from app.moodboard.infrastructure.persistence.sqlalchemy_moodboard_orm import MoodboardItemORM


class SqlAlchemyMoodboardRepository(MoodboardRepository):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def get_items(self, edition_id: int, *, deleted: bool = False) -> list[MoodboardItem]:
        query = (
            select(MoodboardItemORM)
            .where(
                MoodboardItemORM.edition_id == edition_id,
                MoodboardItemORM.deleted_at.is_not(None)
                if deleted
                else MoodboardItemORM.deleted_at.is_(None),
            )
            .order_by(MoodboardItemORM.id)
        )
        return [self._to_domain(row) for row in (await self._session.execute(query)).scalars()]

    async def find_item_by_id(self, item_id: int) -> MoodboardItem | None:
        row = await self._session.get(MoodboardItemORM, item_id)
        return self._to_domain(row) if row and row.deleted_at is None else None

    async def add_item(self, item: MoodboardItem) -> MoodboardItem:
        orm = MoodboardItemORM(
            edition_id=item.edition_id, **self._columns(item.frame), **self._content_columns(item.content)
        )
        self._session.add(orm)
        await self._session.flush()
        return self._to_domain(orm)

    async def save_frames(self, frames: Mapping[int, Frame]) -> None:
        for item_id, frame in frames.items():
            await self._session.execute(
                update(MoodboardItemORM).where(MoodboardItemORM.id == item_id).values(**self._columns(frame))
            )

    async def save_content(self, item_id: int, content: Content) -> None:
        await self._session.execute(
            update(MoodboardItemORM)
            .where(MoodboardItemORM.id == item_id)
            .values(**self._content_columns(content))
        )

    async def set_deleted_at(self, item_ids: Collection[int], moment: datetime | None) -> None:
        await self._session.execute(
            update(MoodboardItemORM).where(MoodboardItemORM.id.in_(item_ids)).values(deleted_at=moment)
        )

    async def get_items_deleted_before(self, moment: datetime) -> list[MoodboardItem]:
        query = select(MoodboardItemORM).where(MoodboardItemORM.deleted_at < moment)
        return [self._to_domain(row) for row in (await self._session.execute(query)).scalars()]

    async def purge_items(self, item_ids: Collection[int]) -> None:
        await self._session.execute(delete(MoodboardItemORM).where(MoodboardItemORM.id.in_(item_ids)))

    @staticmethod
    def _columns(frame: Frame) -> dict[str, float]:
        return {"x": frame.x, "y": frame.y, "width": frame.width, "height": frame.height}

    @staticmethod
    def _content_columns(content: Content) -> dict[str, Any]:
        match content:
            case ImageContent():
                return {"kind": "image", "image_token": content.token}
            case RectangleContent():
                return {"kind": "rectangle", "color": content.color}
            case TextContent():
                return {"kind": "text", "text": content.text, "text_size": content.size.value}

    @staticmethod
    def _content(orm: MoodboardItemORM) -> Content:
        match orm.kind:
            case "image":
                return ImageContent(token=orm.image_token)
            case "rectangle":
                return RectangleContent(color=orm.color)
            case "text":
                return TextContent(text=orm.text, size=TextSize(orm.text_size))
        raise ValueError(f"Unknown moodboard item: {orm.kind}")

    @classmethod
    def _to_domain(cls, orm: MoodboardItemORM) -> MoodboardItem:
        return MoodboardItem(
            id=orm.id,
            edition_id=orm.edition_id,
            frame=Frame(x=orm.x, y=orm.y, width=orm.width, height=orm.height),
            content=cls._content(orm),
        )
