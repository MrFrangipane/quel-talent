from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.associations.domain.models.association import Association
from app.associations.domain.repositories.association_repository import AssociationRepository
from app.associations.infrastructure.persistence.sqlalchemy_association_orm import AssociationORM


class SqlAlchemyAssociationRepository(AssociationRepository):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def get_all_associations(self) -> list[Association]:
        result = await self._session.execute(
            select(AssociationORM).order_by(func.lower(AssociationORM.name), AssociationORM.id)
        )
        return [association_from_orm(row) for row in result.scalars()]

    async def find_association_by_id(self, association_id: int) -> Association | None:
        row = await self._session.get(AssociationORM, association_id)
        return association_from_orm(row) if row else None

    async def find_association_by_slug(self, slug: str) -> Association | None:
        return await self._find(AssociationORM.slug == slug)

    async def find_association_by_join_secret(self, secret: str) -> Association | None:
        return await self._find(AssociationORM.join_secret == secret)

    async def _find(self, condition: Any) -> Association | None:
        row = (await self._session.execute(select(AssociationORM).where(condition))).scalar_one_or_none()
        return association_from_orm(row) if row else None

    async def save_association(self, association: Association) -> Association:
        orm = await self._session.get(AssociationORM, association.id) if association.id else None
        if orm is None:
            orm = AssociationORM()
            self._session.add(orm)
        orm.name = association.name
        orm.slug = association.slug
        orm.is_active = association.is_active
        orm.join_secret = association.join_secret
        orm.color = association.color
        orm.logo_token = association.logo_token
        await self._session.flush()
        return association_from_orm(orm)


def association_from_orm(orm: AssociationORM) -> Association:
    return Association(
        id=orm.id,
        name=orm.name,
        slug=orm.slug,
        is_active=orm.is_active,
        join_secret=orm.join_secret,
        color=orm.color,
        logo_token=orm.logo_token,
    )
