from app.organizations.application.dto.organizations_dto import (
    OrganizationMemberResponse,
    OrganizationResponse,
    to_member_response,
    to_organization_response,
)
from app.organizations.domain.repositories.organization_repository import OrganizationRepository
from app.organizations.domain.services.organization_members import OrganizationMembers
from app.shared.domain.errors import NotFound


class GetOrganizationsQuery:
    def __init__(self, repo: OrganizationRepository):
        self._repo = repo

    async def execute(self) -> list[OrganizationResponse]:
        return [to_organization_response(item) for item in await self._repo.get_all_organizations()]


class GetOrganizationMembersQuery:
    def __init__(self, repo: OrganizationRepository, members: OrganizationMembers):
        self._repo = repo
        self._members = members

    async def execute(self, organization_id: int) -> list[OrganizationMemberResponse]:
        organization = await self._repo.find_organization_by_id(organization_id)
        if organization is None:
            raise NotFound("Organization not found")
        return [to_member_response(member) for member in await self._members.get_members(organization)]
