from app.associations.application.dto.branding_dto import BrandingResponse, ColorRequest, to_branding_response
from app.associations.domain.models.association import Association
from app.associations.domain.repositories.association_repository import AssociationRepository
from app.associations.domain.services.logos import LogoLinks, LogoPreparer, LogoStorage
from app.shared.domain.errors import BusinessRuleViolation


class SaveColorCommand:
    def __init__(self, repo: AssociationRepository, links: LogoLinks):
        self._repo = repo
        self._links = links

    async def execute(self, association: Association, body: ColorRequest) -> BrandingResponse:
        association.color = body.color.lower()
        return to_branding_response(await self._repo.save_association(association), self._links)


class SaveLogoCommand:
    def __init__(
        self,
        repo: AssociationRepository,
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

    async def execute(self, association: Association, content: bytes) -> BrandingResponse:
        if len(content) > self._max_size:
            raise BusinessRuleViolation(
                f"Fichier trop volumineux (maximum {self._max_size // (1024 * 1024)} Mo)"
            )
        logo = await self._preparer.prepare(content)
        await self._storage.store(association.replace_logo(), logo)
        return to_branding_response(await self._repo.save_association(association), self._links)


class RemoveLogoCommand:
    """Back to the app's own."""

    def __init__(self, repo: AssociationRepository, links: LogoLinks):
        self._repo = repo
        self._links = links

    async def execute(self, association: Association) -> BrandingResponse:
        association.logo_token = ""
        return to_branding_response(await self._repo.save_association(association), self._links)
