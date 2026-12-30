import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.associations.domain.models.association import Association
from app.associations.domain.services.association_members import AssociationMember, AssociationMembers
from app.identity.domain.models.role import Role
from app.identity.infrastructure.persistence.sqlalchemy_user_repository import SqlAlchemyUserRepository
from app.shared.domain.errors import PermissionDenied
from app.shared.persistence.association_scope import enter_association


class IdentityAssociationMembers(AssociationMembers):
    def __init__(self, session: AsyncSession):
        self._session = session

    def _users_of(self, association: Association) -> SqlAlchemyUserRepository:
        enter_association(self._session, association.id)
        return SqlAlchemyUserRepository(self._session)

    async def get_members(self, association: Association) -> list[AssociationMember]:
        return [
            AssociationMember(user.id, user.display_name, user.email, Role.ADMIN in user.roles)
            for user in await self._users_of(association).get_members()
            if user.is_active
        ]

    async def join(self, association: Association, user_id: uuid.UUID) -> None:
        users = self._users_of(association)
        member = await users.find_member(user_id)
        if member is not None:
            if not member.is_active:
                raise PermissionDenied("Votre accès à cette association a été désactivé")
            return
        user = await users.find_user_by_id(user_id)
        try:
            async with self._session.begin_nested():
                await users.save_member(user)
        except IntegrityError:
            pass  # joined twice at the same time, e.g. a double click

    async def appoint_admin(self, association: Association, user_id: uuid.UUID) -> bool:
        users = self._users_of(association)
        member = await users.find_member(user_id)
        if member is None or not member.is_active:
            return False
        member.roles.add(Role.ADMIN)
        await users.save_member(member)
        return True
