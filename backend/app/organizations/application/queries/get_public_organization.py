from collections.abc import Callable

from app.organizations.application.dto.branding_dto import (
    PublicOrganizationResponse,
    to_public_organization_response,
)
from app.organizations.domain.repositories.organization_repository import OrganizationRepository
from app.organizations.domain.services.logos import LogoLinks


class GetPublicOrganizationQuery:
    """The organization a public link turned out to be about: only once that link was opened."""

    def __init__(
        self, repo: OrganizationRepository, links: LogoLinks, current_organization_id: Callable[[], int]
    ):
        self._repo = repo
        self._links = links
        self._current_organization_id = current_organization_id

    async def execute(self) -> PublicOrganizationResponse:
        organization = await self._repo.find_organization_by_id(self._current_organization_id())
        return to_public_organization_response(organization, self._links)
