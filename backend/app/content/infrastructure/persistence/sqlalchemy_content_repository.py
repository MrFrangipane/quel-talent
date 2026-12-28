from sqlalchemy import Text, cast, delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.content.domain.models.content import ContentField, ContentScope, EditionContent, FieldType
from app.content.domain.repositories.content_repository import ContentRepository
from app.content.infrastructure.persistence.sqlalchemy_content_orm import ContentFieldORM, EditionContentORM

_COLUMNS = (
    "name", "color", "secondary_color", "background_color", "text_color", "banner_url", "logo_url",
    "description",
)  # fmt: skip


class SqlAlchemyContentRepository(ContentRepository):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def find_edition(self, occurrence_id: int) -> EditionContent | None:
        row = await self._session.get(EditionContentORM, occurrence_id)
        return self._to_domain(row) if row else None

    async def save_edition(self, content: EditionContent) -> None:
        orm = await self._session.get(EditionContentORM, content.occurrence_id)
        if orm is None:
            orm = EditionContentORM(occurrence_id=content.occurrence_id)
            self._session.add(orm)
        for column in _COLUMNS:
            setattr(orm, column, getattr(content, column))
        orm.field_values = dict(content.field_values)
        await self._session.flush()

    async def find_editions_by_image(self, url_part: str) -> list[EditionContent]:
        columns = (
            EditionContentORM.banner_url,
            EditionContentORM.logo_url,
            cast(EditionContentORM.field_values, Text),
        )
        found = columns[0].contains(url_part, autoescape=True)
        for column in columns[1:]:
            found = found | column.contains(url_part, autoescape=True)
        result = await self._session.execute(
            select(EditionContentORM).where(found).order_by(EditionContentORM.name)
        )
        return [self._to_domain(row) for row in result.scalars()]

    async def get_fields(self, occurrence_id: int) -> list[ContentField]:
        return await self._fields(
            select(ContentFieldORM)
            .where(ContentFieldORM.occurrence_id == occurrence_id)
            .order_by(ContentFieldORM.position, ContentFieldORM.id)
        )

    async def get_all_fields(self) -> list[ContentField]:
        return await self._fields(select(ContentFieldORM).order_by(ContentFieldORM.id))

    async def replace_fields(self, occurrence_id: int, fields: list[ContentField]) -> None:
        await self._session.execute(
            delete(ContentFieldORM).where(ContentFieldORM.occurrence_id == occurrence_id)
        )
        self._session.add_all(
            ContentFieldORM(
                occurrence_id=occurrence_id,
                scope=f.scope.value,
                key=f.key,
                label=f.label,
                type=f.type.value,
                position=position,
            )
            for position, f in enumerate(fields)
        )
        await self._session.flush()

    async def _fields(self, query) -> list[ContentField]:
        rows = (await self._session.execute(query)).scalars()
        return [ContentField(ContentScope(r.scope), r.key, r.label, FieldType(r.type)) for r in rows]

    @staticmethod
    def _to_domain(orm: EditionContentORM) -> EditionContent:
        return EditionContent(
            occurrence_id=orm.occurrence_id,
            field_values=dict(orm.field_values),
            **{column: getattr(orm, column) for column in _COLUMNS},
        )
