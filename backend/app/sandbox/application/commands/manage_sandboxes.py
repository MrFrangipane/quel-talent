import logging
from datetime import date

from app.erasure.domain.services.ports import OrganizationData
from app.organizations.application.commands.manage_organizations import CreateOrganizationCommand
from app.organizations.application.dto.organizations_dto import (
    CreateOrganizationRequest,
    OrganizationResponse,
    to_organization_response,
)
from app.organizations.domain.models.organization import Organization
from app.organizations.domain.repositories.organization_repository import OrganizationRepository
from app.organizations.domain.services.organization_members import OrganizationDefaults
from app.sandbox.application.sample_data import SampleData
from app.sandbox.domain.services.ports import SandboxFiles
from app.shared.domain.errors import BusinessRuleViolation, NotFound
from app.shared.domain.services.unit_of_work import UnitOfWork

_logger = logging.getLogger(__name__)


class CreateSandboxCommand:
    """An organization with sample data. The only way to have one: it is never made out of an existing one."""

    def __init__(
        self,
        repo: OrganizationRepository,
        create_organization: CreateOrganizationCommand,
        sample_data: SampleData,
        files: SandboxFiles,
    ):
        self._repo = repo
        self._create_organization = create_organization
        self._sample_data = sample_data
        self._files = files

    async def execute(self, body: CreateOrganizationRequest, today: date) -> OrganizationResponse:
        created = await self._create_organization.execute(body)
        organization = await self._repo.find_organization_by_id(created.id)
        organization.sandbox_filled_on = today
        await self._repo.save_organization(organization)
        try:
            await self._sample_data.fill(organization, today)
        except Exception:  # the transaction is rolled back: do not keep the files of nothing
            await self._files.delete(self._files.stored)
            raise
        _logger.info("Sandbox %s created", organization.slug)
        return to_organization_response(organization)


class ResetSandboxCommand:
    """Erases everything in a sandbox and fills it again. Its members, their roles and its link stay.

    All or nothing: if anything fails, the former data and files are still there."""

    def __init__(
        self,
        repo: OrganizationRepository,
        defaults: OrganizationDefaults,
        data: OrganizationData,
        files: SandboxFiles,
        sample_data: SampleData,
        unit_of_work: UnitOfWork,
    ):
        self._repo = repo
        self._defaults = defaults
        self._data = data
        self._files = files
        self._sample_data = sample_data
        self._unit_of_work = unit_of_work

    async def execute(self, organization_id: int, today: date) -> None:
        await self._data.enter(organization_id)
        organization = await self._repo.find_organization_by_id(organization_id)
        if organization is None:
            raise NotFound("Organization not found")
        if not organization.is_sandbox:
            raise BusinessRuleViolation("Cette organisation n'est pas un bac à sable")
        former = await self._data.list_files()
        try:
            await self._fill_again(organization, today)
            former = await self._data.without_used(former)
        except Exception:
            await self._files.delete(self._files.stored)
            raise
        # The files cannot be put back: they only go once the new data is saved. When the commit itself fails,
        # nobody knows whether the database applied it: both are kept.
        await self._unit_of_work.commit()
        await self._files.delete(former)
        _logger.info("Sandbox %s reset", organization.slug)

    async def _fill_again(self, organization: Organization, today: date) -> None:
        await self._data.empty_sandbox()
        organization.sandbox_filled_on = today
        await self._repo.save_organization(organization)
        await self._defaults.create(organization)
        await self._sample_data.fill(organization, today)
