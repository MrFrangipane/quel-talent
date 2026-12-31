from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.organizations.domain.models.organization import Organization
from app.organizations.domain.repositories.organization_repository import OrganizationRepository
from app.organizations.infrastructure.persistence.sqlalchemy_organization_orm import OrganizationORM


class SqlAlchemyOrganizationRepository(OrganizationRepository):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def get_all_organizations(self) -> list[Organization]:
        result = await self._session.execute(
            select(OrganizationORM).order_by(func.lower(OrganizationORM.name), OrganizationORM.id)
        )
        return [organization_from_orm(row) for row in result.scalars()]

    async def find_organization_by_id(self, organization_id: int) -> Organization | None:
        row = await self._session.get(OrganizationORM, organization_id)
        return organization_from_orm(row) if row else None

    async def find_organization_by_slug(self, slug: str) -> Organization | None:
        return await self._find(OrganizationORM.slug == slug)

    async def find_organization_by_join_secret(self, secret: str) -> Organization | None:
        return await self._find(OrganizationORM.join_secret == secret)

    async def _find(self, condition: Any) -> Organization | None:
        row = (await self._session.execute(select(OrganizationORM).where(condition))).scalar_one_or_none()
        return organization_from_orm(row) if row else None

    async def save_organization(self, organization: Organization) -> Organization:
        orm = await self._session.get(OrganizationORM, organization.id) if organization.id else None
        if orm is None:
            orm = OrganizationORM()
            self._session.add(orm)
        orm.name = organization.name
        orm.slug = organization.slug
        orm.is_active = organization.is_active
        orm.join_secret = organization.join_secret
        orm.color = organization.color
        orm.logo_token = organization.logo_token
        orm.sandbox_filled_on = organization.sandbox_filled_on
        await self._session.flush()
        return organization_from_orm(orm)


def organization_from_orm(orm: OrganizationORM) -> Organization:
    return Organization(
        id=orm.id,
        name=orm.name,
        slug=orm.slug,
        is_active=orm.is_active,
        join_secret=orm.join_secret,
        color=orm.color,
        logo_token=orm.logo_token,
        sandbox_filled_on=orm.sandbox_filled_on,
    )
