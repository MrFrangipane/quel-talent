import logging

from pydantic import BaseModel

from app.erasure.domain.services.ports import FileRemover, OrganizationData
from app.organizations.domain.repositories.organization_repository import OrganizationRepository
from app.shared.domain.errors import BusinessRuleViolation, NotFound
from app.shared.domain.services.unit_of_work import UnitOfWork

_logger = logging.getLogger(__name__)


class DeleteOrganizationRequest(BaseModel):
    name: str  # of the organization, typed again: nothing brings it back


class DeleteOrganizationCommand:
    """For good, with its files. A real organization must be deactivated first; a sandbox need not."""

    def __init__(
        self,
        repo: OrganizationRepository,
        data: OrganizationData,
        files: FileRemover,
        unit_of_work: UnitOfWork,
    ):
        self._repo = repo
        self._data = data
        self._files = files
        self._unit_of_work = unit_of_work

    async def execute(self, organization_id: int, body: DeleteOrganizationRequest) -> None:
        await self._data.enter(organization_id)
        organization = await self._repo.find_organization_by_id(organization_id)
        if organization is None:
            raise NotFound("Organization not found")
        if body.name.strip() != organization.name:
            raise BusinessRuleViolation("Ce n'est pas le nom de cette organisation")
        files = await self._data.list_files()
        await self._data.delete_organization()
        files = await self._data.without_used(files)
        # The files cannot be put back: they only go once the rest is.
        await self._unit_of_work.commit()
        await self._files.delete(files)
        _logger.warning("Organization %s deleted", organization.slug)
