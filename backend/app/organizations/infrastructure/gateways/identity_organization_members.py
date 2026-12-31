import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.identity.domain.models.role import Role
from app.identity.infrastructure.persistence.sqlalchemy_user_repository import SqlAlchemyUserRepository
from app.organizations.domain.models.organization import Organization
from app.organizations.domain.services.organization_members import OrganizationMember, OrganizationMembers
from app.shared.domain.errors import PermissionDenied
from app.shared.persistence.organization_scope import enter_organization

# What those who join a sandbox may do. Not its settings, nor its members: they share it with others.
SANDBOX_ROLES = frozenset({Role.STAFF, Role.ACCOUNTANT, Role.COMMUNICATION})


class IdentityOrganizationMembers(OrganizationMembers):
    def __init__(self, session: AsyncSession):
        self._session = session

    def _users_of(self, organization: Organization) -> SqlAlchemyUserRepository:
        enter_organization(self._session, organization.id)
        return SqlAlchemyUserRepository(self._session)

    async def get_members(self, organization: Organization) -> list[OrganizationMember]:
        return [
            OrganizationMember(user.id, user.display_name, user.email, Role.ADMIN in user.roles)
            for user in await self._users_of(organization).get_members()
            if user.is_active
        ]

    async def join(self, organization: Organization, user_id: uuid.UUID) -> None:
        users = self._users_of(organization)
        member = await users.find_member(user_id)
        if member is not None:
            if not member.is_active:
                raise PermissionDenied("Votre accès à cette organisation a été désactivé")
            return
        user = await users.find_user_by_id(user_id)
        if organization.is_sandbox:
            user.roles = set(SANDBOX_ROLES)
        try:
            async with self._session.begin_nested():
                await users.save_member(user)
        except IntegrityError:
            pass  # joined twice at the same time, e.g. a double click

    async def appoint_admin(self, organization: Organization, user_id: uuid.UUID) -> bool:
        users = self._users_of(organization)
        member = await users.find_member(user_id)
        if member is None or not member.is_active:
            return False
        member.roles.add(Role.ADMIN)
        await users.save_member(member)
        return True
