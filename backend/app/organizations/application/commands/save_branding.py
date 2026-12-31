from app.organizations.application.dto.branding_dto import (
    BrandingResponse,
    ColorRequest,
    to_branding_response,
)
from app.organizations.domain.models.organization import Organization
from app.organizations.domain.repositories.organization_repository import OrganizationRepository
from app.organizations.domain.services.logos import LogoLinks, LogoPreparer, LogoStorage
from app.shared.domain.errors import BusinessRuleViolation, NotFound


class SaveColorCommand:
    def __init__(self, repo: OrganizationRepository, links: LogoLinks):
        self._repo = repo
        self._links = links

    async def execute(self, organization: Organization, body: ColorRequest) -> BrandingResponse:
        organization.color = body.color.lower()
        return to_branding_response(await self._repo.save_organization(organization), self._links)


class SaveLogoCommand:
    def __init__(
        self,
        repo: OrganizationRepository,
        preparer: LogoPreparer,
        storage: LogoStorage,
        links: LogoLinks,
        max_size: int,
    ):
        self._repo = repo
        self._preparer = preparer
        self._storage = storage
        self._links = links
        self._max_size = max_size

    async def execute(self, organization: Organization, content: bytes) -> BrandingResponse:
        if len(content) > self._max_size:
            raise BusinessRuleViolation(
                f"Fichier trop volumineux (maximum {self._max_size // (1024 * 1024)} Mo)"
            )
        logo = await self._preparer.prepare(content)
        await self._storage.store(organization.replace_logo(), logo)
        return to_branding_response(await self._repo.save_organization(organization), self._links)


class SaveLogoOfCommand:
    """For a superuser, who may not be a member: the logo of an organization they just created."""

    def __init__(self, repo: OrganizationRepository, save_logo: SaveLogoCommand):
        self._repo = repo
        self._save_logo = save_logo

    async def execute(self, organization_id: int, content: bytes) -> BrandingResponse:
        organization = await self._repo.find_organization_by_id(organization_id)
        if organization is None:
            raise NotFound("Organization not found")
        return await self._save_logo.execute(organization, content)


class RemoveLogoCommand:
    """Back to the app's own."""

    def __init__(self, repo: OrganizationRepository, links: LogoLinks):
        self._repo = repo
        self._links = links

    async def execute(self, organization: Organization) -> BrandingResponse:
        organization.logo_token = ""
        return to_branding_response(await self._repo.save_organization(organization), self._links)
