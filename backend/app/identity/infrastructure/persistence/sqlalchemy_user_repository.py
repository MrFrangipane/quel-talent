import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.identity.domain.models.membership import Membership
from app.identity.domain.models.role import Role
from app.identity.domain.models.user import User
from app.identity.domain.repositories.user_repository import UserRepository
from app.identity.infrastructure.persistence.sqlalchemy_user_orm import MembershipORM, UserORM
from app.organizations.infrastructure.persistence.sqlalchemy_organization_orm import OrganizationORM
from app.organizations.infrastructure.persistence.sqlalchemy_organization_repository import (
    organization_from_orm,
)
from app.shared.persistence.organization_scope import current_organization_id, every_organization


class SqlAlchemyUserRepository(UserRepository):
    def __init__(self, session: AsyncSession):
        self._session = session

    # ── Accounts ──────────────────────────────────────────
    async def find_user_by_id(self, user_id: uuid.UUID) -> User | None:
        row = await self._session.get(UserORM, user_id)
        return self._to_domain(row) if row else None

    async def find_user_by_idp_sub(self, idp_sub: str) -> User | None:
        result = await self._session.execute(select(UserORM).where(UserORM.idp_sub == idp_sub))
        row = result.scalar_one_or_none()
        return self._to_domain(row) if row else None

    async def count_users(self) -> int:
        return (await self._session.execute(select(func.count(UserORM.id)))).scalar_one()

    async def save_user(self, user: User) -> None:
        orm = await self._session.get(UserORM, user.id)
        if orm is None:
            orm = UserORM(id=user.id)
            self._session.add(orm)
        orm.idp_sub = user.idp_sub
        orm.email = user.email
        orm.name = user.name
        orm.surname = user.surname
        orm.is_superuser = user.is_superuser
        await self._session.flush()

    async def get_memberships(self, user_id: uuid.UUID) -> list[Membership]:
        with every_organization(self._session):
            rows = (
                await self._session.execute(
                    select(OrganizationORM, MembershipORM.roles, MembershipORM.is_active)
                    .join(MembershipORM, MembershipORM.organization_id == OrganizationORM.id)
                    .where(MembershipORM.user_id == user_id)
                    .order_by(func.lower(OrganizationORM.name), OrganizationORM.id)
                )
            ).all()
        return [
            Membership(organization_from_orm(organization), frozenset(_roles(roles)), is_active)
            for organization, roles, is_active in rows
        ]

    # ── Members of the organization of the request ─────────
    async def get_members(self) -> list[User]:
        rows = await self._session.execute(
            select(UserORM, MembershipORM)
            .join(MembershipORM, MembershipORM.user_id == UserORM.id)
            .order_by(UserORM.name, UserORM.surname)
        )
        return [self._to_domain(user, membership) for user, membership in rows]

    async def find_member(self, user_id: uuid.UUID) -> User | None:
        membership = await self._find_membership(user_id)
        if membership is None:
            return None
        return self._to_domain(await self._session.get_one(UserORM, user_id), membership)

    async def save_member(self, user: User) -> None:
        await self.save_user(user)
        membership = await self._find_membership(user.id)
        if membership is None:
            membership = MembershipORM(user_id=user.id)
            self._session.add(membership)
        membership.roles = sorted(role.value for role in user.roles)
        membership.is_active = user.is_active
        await self._session.flush()

    async def _find_membership(self, user_id: uuid.UUID) -> MembershipORM | None:
        key = {"user_id": user_id, "organization_id": current_organization_id(self._session)}
        return await self._session.get(MembershipORM, key)

    # ── Mappers ───────────────────────────────────────────
    @staticmethod
    def _to_domain(orm: UserORM, membership: MembershipORM | None = None) -> User:
        return User(
            id=orm.id,
            idp_sub=orm.idp_sub,
            email=orm.email,
            name=orm.name,
            surname=orm.surname,
            is_superuser=orm.is_superuser,
            roles=_roles(membership.roles) if membership else set(),
            is_active=membership.is_active if membership else True,
        )


def _roles(values: list[str] | None) -> set[Role]:
    return {Role(role) for role in values or [] if role in Role._value2member_map_}
