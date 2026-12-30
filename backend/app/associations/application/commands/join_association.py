import logging
import uuid

from app.associations.application.dto.associations_dto import (
    JoinedAssociationResponse,
    JoinLinkResponse,
)
from app.associations.application.dto.branding_dto import (
    PublicAssociationResponse,
    to_public_association_response,
)
from app.associations.domain.models.association import Association
from app.associations.domain.repositories.association_repository import AssociationRepository
from app.associations.domain.services.association_members import AssociationMembers
from app.associations.domain.services.logos import LogoLinks
from app.shared.domain.errors import NotFound
from app.shared.domain.services.rate_limiter import RateLimiter

_logger = logging.getLogger(__name__)


class ReplaceJoinLinkCommand:
    """For a link that was shared too widely. Those who already joined stay."""

    def __init__(self, repo: AssociationRepository):
        self._repo = repo

    async def execute(self, association: Association) -> JoinLinkResponse:
        association.replace_join_secret()
        await self._repo.save_association(association)
        return JoinLinkResponse(secret=association.join_secret)


class _JoinLink:
    def __init__(self, repo: AssociationRepository, rate_limiter: RateLimiter):
        self._repo = repo
        self._rate_limiter = rate_limiter

    async def find(self, client_key: str, secret: str) -> Association:
        """Limited per client: secrets cannot be guessed, but they must not be tried in bulk either."""
        self._rate_limiter.check(client_key)
        association = await self._repo.find_association_by_join_secret(secret)
        if association is None or not association.is_active:
            self._rate_limiter.record_failure(client_key, "join link")
            raise NotFound("Ce lien n'est plus valide : demandez le nouveau à votre association")
        return association


class GetJoinPreviewQuery:
    """What a join link shows before logging in."""

    def __init__(self, repo: AssociationRepository, rate_limiter: RateLimiter, links: LogoLinks):
        self._link = _JoinLink(repo, rate_limiter)
        self._links = links

    async def execute(self, client_key: str, secret: str) -> PublicAssociationResponse:
        association = await self._link.find(client_key, secret)
        return to_public_association_response(association, self._links)


class JoinAssociationCommand:
    """The new member has no role: they wait for an admin to give them one."""

    def __init__(self, repo: AssociationRepository, members: AssociationMembers, rate_limiter: RateLimiter):
        self._link = _JoinLink(repo, rate_limiter)
        self._members = members

    async def execute(self, client_key: str, secret: str, user_id: uuid.UUID) -> JoinedAssociationResponse:
        association = await self._link.find(client_key, secret)
        await self._members.join(association, user_id)
        _logger.info("User %s joined association %s", user_id, association.slug)
        return JoinedAssociationResponse(slug=association.slug)
