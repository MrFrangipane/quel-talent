import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.identity.domain.models.role import Role
from app.identity.domain.models.user import User
from app.identity.domain.repositories.user_repository import UserRepository
from app.identity.infrastructure.persistence.sqlalchemy_user_orm import UserORM


class SqlAlchemyUserRepository(UserRepository):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def get_all_users(self) -> list[User]:
        result = await self._session.execute(select(UserORM).order_by(UserORM.name, UserORM.surname))
        return [self._to_domain(row) for row in result.scalars()]

    async def find_user_by_id(self, user_id: uuid.UUID) -> User | None:
        row = await self._session.get(UserORM, user_id)
        return self._to_domain(row) if row else None

    async def find_user_by_idp_sub(self, idp_sub: str) -> User | None:
        result = await self._session.execute(select(UserORM).where(UserORM.idp_sub == idp_sub))
        row = result.scalar_one_or_none()
        return self._to_domain(row) if row else None

    async def count_users(self) -> int:
        return (await self._session.execute(select(func.count(UserORM.id)))).scalar_one()

    async def save_user(self, user: User) -> User:
        orm = await self._session.get(UserORM, user.id)
        if orm is None:
            orm = UserORM(id=user.id)
            self._session.add(orm)
        orm.idp_sub = user.idp_sub
        orm.email = user.email
        orm.name = user.name
        orm.surname = user.surname
        orm.roles = sorted(role.value for role in user.roles)
        orm.is_active = user.is_active
        await self._session.flush()
        return self._to_domain(orm)

    # ── Mappers ───────────────────────────────────────────
    @staticmethod
    def _to_domain(orm: UserORM) -> User:
        return User(
            id=orm.id,
            idp_sub=orm.idp_sub,
            email=orm.email,
            name=orm.name,
            surname=orm.surname,
            roles={Role(role) for role in orm.roles or [] if role in Role._value2member_map_},
            is_active=orm.is_active,
        )
