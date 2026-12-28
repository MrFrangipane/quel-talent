from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ticketing.domain.models.invitee import Invitee
from app.ticketing.domain.repositories.invitee_repository import InviteeRepository
from app.ticketing.infrastructure.persistence.sqlalchemy_attendee_orm import InviteeORM


class SqlAlchemyInviteeRepository(InviteeRepository):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def get_invitees(self, occurrence_id: int) -> list[Invitee]:
        result = await self._session.execute(
            select(InviteeORM)
            .where(InviteeORM.occurrence_id == occurrence_id)
            .order_by(InviteeORM.first_name, InviteeORM.last_name, InviteeORM.email)
        )
        return [self._to_domain(row) for row in result.scalars()]

    async def find_invitee(self, invitee_id: int) -> Invitee | None:
        orm = await self._session.get(InviteeORM, invitee_id)
        return self._to_domain(orm) if orm else None

    async def find_by_email(self, occurrence_id: int, email: str) -> Invitee | None:
        result = await self._session.execute(
            select(InviteeORM).where(InviteeORM.occurrence_id == occurrence_id, InviteeORM.email == email)
        )
        orm = result.scalar_one_or_none()
        return self._to_domain(orm) if orm else None

    async def find_by_linked_attendee(self, occurrence_id: int, attendee_id: str) -> Invitee | None:
        result = await self._session.execute(
            select(InviteeORM).where(
                InviteeORM.occurrence_id == occurrence_id, InviteeORM.linked_attendee_id == attendee_id
            )
        )
        orm = result.scalars().first()
        return self._to_domain(orm) if orm else None

    async def save_invitee(self, invitee: Invitee) -> Invitee:
        orm = await self._session.get(InviteeORM, invitee.id) if invitee.id is not None else None
        if orm is None:
            orm = InviteeORM(occurrence_id=invitee.occurrence_id)
            self._session.add(orm)
        self._apply(orm, invitee)
        await self._session.flush()
        await self._session.refresh(orm)
        return self._to_domain(orm)

    async def save_invitees(self, invitees: list[Invitee]) -> None:
        for invitee in invitees:
            orm = await self._session.get(InviteeORM, invitee.id)
            if orm is not None:
                self._apply(orm, invitee)
        await self._session.flush()

    async def add_invitees(self, invitees: list[Invitee]) -> None:
        for invitee in invitees:
            orm = InviteeORM(occurrence_id=invitee.occurrence_id)
            self._apply(orm, invitee)
            self._session.add(orm)
        await self._session.flush()

    async def delete_invitee(self, invitee_id: int) -> bool:
        result = await self._session.execute(delete(InviteeORM).where(InviteeORM.id == invitee_id))
        await self._session.flush()
        return bool(result.rowcount)

    async def delete_invitees_by_id(self, invitee_ids: list[int]) -> int:
        result = await self._session.execute(delete(InviteeORM).where(InviteeORM.id.in_(invitee_ids)))
        await self._session.flush()
        return result.rowcount or 0

    async def delete_invitees(self, occurrence_id: int) -> int:
        query = delete(InviteeORM).where(InviteeORM.occurrence_id == occurrence_id)
        result = await self._session.execute(query)
        await self._session.flush()
        return result.rowcount or 0

    # ── Mappers ───────────────────────────────────────────
    @staticmethod
    def _apply(orm: InviteeORM, invitee: Invitee) -> None:
        orm.email = invitee.email
        orm.first_name = invitee.first_name
        orm.last_name = invitee.last_name
        orm.group = invitee.group
        orm.linked_attendee_id = invitee.linked_attendee_id
        orm.other_attendee_ids = sorted(invitee.other_attendee_ids)
        orm.added_by_email = invitee.added_by_email
        orm.waitlisted_at = invitee.waitlisted_at
        orm.offered_at = invitee.offered_at
        orm.declined_at = invitee.declined_at

    @staticmethod
    def _to_domain(orm: InviteeORM) -> Invitee:
        return Invitee(
            id=orm.id,
            occurrence_id=orm.occurrence_id,
            email=orm.email,
            first_name=orm.first_name,
            last_name=orm.last_name,
            group=orm.group,
            linked_attendee_id=orm.linked_attendee_id,
            other_attendee_ids=frozenset(orm.other_attendee_ids or []),
            added_by_email=orm.added_by_email,
            added_at=orm.added_at,
            waitlisted_at=orm.waitlisted_at,
            offered_at=orm.offered_at,
            declined_at=orm.declined_at,
        )
