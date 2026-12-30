import logging
import uuid

from app.associations.application.dto.associations_dto import (
    AssociationResponse,
    CreateAssociationRequest,
    UpdateAssociationRequest,
    to_association_response,
)
from app.associations.domain.models.association import Association
from app.associations.domain.repositories.association_repository import AssociationRepository
from app.associations.domain.services.association_members import AssociationDefaults, AssociationMembers
from app.shared.domain.errors import AlreadyExists, NotFound

_logger = logging.getLogger(__name__)


class CreateAssociationCommand:
    """An association nobody is in yet: its first members join with its link, then a superuser appoints an
    admin among them."""

    def __init__(self, repo: AssociationRepository, defaults: AssociationDefaults):
        self._repo = repo
        self._defaults = defaults

    async def execute(self, body: CreateAssociationRequest) -> AssociationResponse:
        if await self._repo.find_association_by_slug(body.slug):
            raise AlreadyExists("Une association utilise déjà cette adresse")
        association = await self._repo.save_association(Association(name=body.name.strip(), slug=body.slug))
        await self._defaults.create(association)
        _logger.info("Association %s created", association.slug)
        return to_association_response(association)


class UpdateAssociationCommand:
    def __init__(self, repo: AssociationRepository):
        self._repo = repo

    async def execute(self, association_id: int, body: UpdateAssociationRequest) -> AssociationResponse:
        association = await self._repo.find_association_by_id(association_id)
        if association is None:
            raise NotFound("Association not found")
        association.name = body.name.strip()
        association.is_active = body.is_active
        return to_association_response(await self._repo.save_association(association))


class AppointAdminCommand:
    def __init__(self, repo: AssociationRepository, members: AssociationMembers):
        self._repo = repo
        self._members = members

    async def execute(self, association_id: int, user_id: uuid.UUID) -> None:
        association = await self._repo.find_association_by_id(association_id)
        if association is None or not await self._members.appoint_admin(association, user_id):
            raise NotFound("Member not found")
        _logger.info("User %s appointed admin of association %s", user_id, association.slug)
