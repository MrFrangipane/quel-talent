from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.events.domain.models.event import Edition, Event
from app.events.domain.repositories.event_repository import EditionRepository, EventRepository
from app.events.infrastructure.persistence.sqlalchemy_event_orm import EditionORM, EventORM


class SqlAlchemyEventRepository(EventRepository):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def get_all_events(self) -> list[Event]:
        result = await self._session.execute(select(EventORM).order_by(EventORM.name))
        return [self._to_domain(row) for row in result.scalars()]

    async def find_event_by_id(self, event_id: int) -> Event | None:
        row = await self._session.get(EventORM, event_id)
        return self._to_domain(row) if row else None

    async def find_event_by_name(self, name: str) -> Event | None:
        result = await self._session.execute(select(EventORM).where(EventORM.name == name))
        row = result.scalar_one_or_none()
        return self._to_domain(row) if row else None

    async def save_event(self, event: Event) -> Event:
        orm = await self._session.get(EventORM, event.id) if event.id else None
        if orm is None:
            orm = EventORM()
            self._session.add(orm)
        orm.name = event.name
        orm.emoji = event.emoji
        await self._session.flush()
        return self._to_domain(orm)

    # ── Mappers ───────────────────────────────────────────
    @staticmethod
    def _to_domain(orm: EventORM) -> Event:
        return Event(id=orm.id, name=orm.name, emoji=orm.emoji)


class SqlAlchemyEditionRepository(EditionRepository):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def get_all_editions(self, event_id: int | None, include_deleted: bool) -> list[Edition]:
        query = select(EditionORM)
        if event_id is not None:
            query = query.where(EditionORM.event_id == event_id)
        if not include_deleted:
            query = query.where(EditionORM.is_deleted.is_(False))
        result = await self._session.execute(query.order_by(EditionORM.date.desc(), EditionORM.id.desc()))
        return [self._to_domain(row) for row in result.scalars()]

    async def find_edition_by_id(self, edition_id: int) -> Edition | None:
        row = await self._session.get(EditionORM, edition_id)
        return self._to_domain(row) if row else None

    async def find_edition_by_name(self, event_id: int, name: str) -> Edition | None:
        result = await self._session.execute(
            select(EditionORM).where(EditionORM.event_id == event_id, EditionORM.name == name)
        )
        row = result.scalar_one_or_none()
        return self._to_domain(row) if row else None

    async def save_edition(self, edition: Edition) -> Edition:
        orm = await self._session.get(EditionORM, edition.id) if edition.id else None
        if orm is None:
            orm = EditionORM()
            self._session.add(orm)
        orm.event_id = edition.event_id
        orm.name = edition.name
        orm.date = edition.date
        orm.helloasso_slugs = list(edition.helloasso_slugs)
        orm.attendance_limit = edition.attendance_limit
        orm.ticket_price = edition.ticket_price
        orm.budget_security_margin_percent = edition.budget_security_margin_percent
        orm.is_deleted = edition.is_deleted
        await self._session.flush()
        return self._to_domain(orm)

    # ── Mappers ───────────────────────────────────────────
    @staticmethod
    def _to_domain(orm: EditionORM) -> Edition:
        return Edition(
            id=orm.id,
            event_id=orm.event_id,
            name=orm.name,
            date=orm.date,
            helloasso_slugs=list(orm.helloasso_slugs or []),
            attendance_limit=orm.attendance_limit,
            ticket_price=orm.ticket_price,
            budget_security_margin_percent=orm.budget_security_margin_percent,
            is_deleted=orm.is_deleted,
        )
