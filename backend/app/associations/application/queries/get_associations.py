from app.associations.application.dto.associations_dto import (
    AssociationMemberResponse,
    AssociationResponse,
    to_association_response,
    to_member_response,
)
from app.associations.domain.repositories.association_repository import AssociationRepository
from app.associations.domain.services.association_members import AssociationMembers
from app.shared.domain.errors import NotFound


class GetAssociationsQuery:
    def __init__(self, repo: AssociationRepository):
        self._repo = repo

    async def execute(self) -> list[AssociationResponse]:
        return [to_association_response(item) for item in await self._repo.get_all_associations()]


class GetAssociationMembersQuery:
    def __init__(self, repo: AssociationRepository, members: AssociationMembers):
        self._repo = repo
        self._members = members

    async def execute(self, association_id: int) -> list[AssociationMemberResponse]:
        association = await self._repo.find_association_by_id(association_id)
        if association is None:
            raise NotFound("Association not found")
        return [to_member_response(member) for member in await self._members.get_members(association)]
