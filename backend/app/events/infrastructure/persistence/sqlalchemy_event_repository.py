from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.events.domain.models.event import Event, Occurrence
from app.events.domain.repositories.event_repository import EventRepository, OccurrenceRepository
from app.events.infrastructure.persistence.sqlalchemy_event_orm import EventORM, OccurrenceORM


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


class SqlAlchemyOccurrenceRepository(OccurrenceRepository):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def get_all_occurrences(self, event_id: int | None, include_deleted: bool) -> list[Occurrence]:
        query = select(OccurrenceORM)
        if event_id is not None:
            query = query.where(OccurrenceORM.event_id == event_id)
        if not include_deleted:
            query = query.where(OccurrenceORM.is_deleted.is_(False))
        result = await self._session.execute(
            query.order_by(OccurrenceORM.date.desc(), OccurrenceORM.id.desc())
        )
        return [self._to_domain(row) for row in result.scalars()]

    async def find_occurrence_by_id(self, occurrence_id: int) -> Occurrence | None:
        row = await self._session.get(OccurrenceORM, occurrence_id)
        return self._to_domain(row) if row else None

    async def find_occurrence_by_name(self, event_id: int, name: str) -> Occurrence | None:
        result = await self._session.execute(
            select(OccurrenceORM).where(OccurrenceORM.event_id == event_id, OccurrenceORM.name == name)
        )
        row = result.scalar_one_or_none()
        return self._to_domain(row) if row else None

    async def save_occurrence(self, occurrence: Occurrence) -> Occurrence:
        orm = await self._session.get(OccurrenceORM, occurrence.id) if occurrence.id else None
        if orm is None:
            orm = OccurrenceORM()
            self._session.add(orm)
        orm.event_id = occurrence.event_id
        orm.name = occurrence.name
        orm.date = occurrence.date
        orm.helloasso_slugs = list(occurrence.helloasso_slugs)
        orm.attendance_limit = occurrence.attendance_limit
        orm.ticket_price = occurrence.ticket_price
        orm.budget_security_margin_percent = occurrence.budget_security_margin_percent
        orm.is_deleted = occurrence.is_deleted
        await self._session.flush()
        return self._to_domain(orm)

    # ── Mappers ───────────────────────────────────────────
    @staticmethod
    def _to_domain(orm: OccurrenceORM) -> Occurrence:
        return Occurrence(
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
