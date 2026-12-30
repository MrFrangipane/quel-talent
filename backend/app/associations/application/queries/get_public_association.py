from collections.abc import Callable

from app.associations.application.dto.branding_dto import (
    PublicAssociationResponse,
    to_public_association_response,
)
from app.associations.domain.repositories.association_repository import AssociationRepository
from app.associations.domain.services.logos import LogoLinks


class GetPublicAssociationQuery:
    """The association a public link turned out to be about: only once that link was opened."""

    def __init__(
        self, repo: AssociationRepository, links: LogoLinks, current_association_id: Callable[[], int]
    ):
        self._repo = repo
        self._links = links
        self._current_association_id = current_association_id

    async def execute(self) -> PublicAssociationResponse:
        association = await self._repo.find_association_by_id(self._current_association_id())
        return to_public_association_response(association, self._links)
