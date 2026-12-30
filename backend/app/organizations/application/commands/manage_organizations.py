import logging
import uuid

from app.organizations.application.dto.organizations_dto import (
    CreateOrganizationRequest,
    OrganizationResponse,
    UpdateOrganizationRequest,
    to_organization_response,
)
from app.organizations.domain.models.organization import Organization
from app.organizations.domain.repositories.organization_repository import OrganizationRepository
from app.organizations.domain.services.organization_members import OrganizationDefaults, OrganizationMembers
from app.shared.domain.errors import AlreadyExists, NotFound

_logger = logging.getLogger(__name__)


class CreateOrganizationCommand:
    """An organization nobody is in yet: its first members join with its link, then a superuser appoints an
    admin among them."""

    def __init__(self, repo: OrganizationRepository, defaults: OrganizationDefaults):
        self._repo = repo
        self._defaults = defaults

    async def execute(self, body: CreateOrganizationRequest) -> OrganizationResponse:
        if await self._repo.find_organization_by_slug(body.slug):
            raise AlreadyExists("Une organisation utilise déjà cette adresse")
        organization = await self._repo.save_organization(
            Organization(name=body.name.strip(), slug=body.slug)
        )
        await self._defaults.create(organization)
        _logger.info("Organization %s created", organization.slug)
        return to_organization_response(organization)


class UpdateOrganizationCommand:
    def __init__(self, repo: OrganizationRepository):
        self._repo = repo

    async def execute(self, organization_id: int, body: UpdateOrganizationRequest) -> OrganizationResponse:
        organization = await self._repo.find_organization_by_id(organization_id)
        if organization is None:
            raise NotFound("Organization not found")
        organization.name = body.name.strip()
        organization.is_active = body.is_active
        return to_organization_response(await self._repo.save_organization(organization))


class AppointAdminCommand:
    def __init__(self, repo: OrganizationRepository, members: OrganizationMembers):
        self._repo = repo
        self._members = members

    async def execute(self, organization_id: int, user_id: uuid.UUID) -> None:
        organization = await self._repo.find_organization_by_id(organization_id)
        if organization is None or not await self._members.appoint_admin(organization, user_id):
            raise NotFound("Member not found")
        _logger.info("User %s appointed admin of organization %s", user_id, organization.slug)
