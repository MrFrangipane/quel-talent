import logging
import uuid

from app.organizations.application.dto.branding_dto import (
    PublicOrganizationResponse,
    to_public_organization_response,
)
from app.organizations.application.dto.organizations_dto import (
    JoinedOrganizationResponse,
    JoinLinkResponse,
)
from app.organizations.domain.models.organization import Organization
from app.organizations.domain.repositories.organization_repository import OrganizationRepository
from app.organizations.domain.services.logos import LogoLinks
from app.organizations.domain.services.organization_members import OrganizationMembers
from app.shared.domain.errors import NotFound
from app.shared.domain.services.rate_limiter import RateLimiter

_logger = logging.getLogger(__name__)


class ReplaceJoinLinkCommand:
    """For a link that was shared too widely. Those who already joined stay."""

    def __init__(self, repo: OrganizationRepository):
        self._repo = repo

    async def execute(self, organization: Organization) -> JoinLinkResponse:
        organization.replace_join_secret()
        await self._repo.save_organization(organization)
        return JoinLinkResponse(secret=organization.join_secret)


class _JoinLink:
    def __init__(self, repo: OrganizationRepository, rate_limiter: RateLimiter):
        self._repo = repo
        self._rate_limiter = rate_limiter

    async def find(self, client_key: str, secret: str) -> Organization:
        """Limited per client: secrets cannot be guessed, but they must not be tried in bulk either."""
        self._rate_limiter.check(client_key)
        organization = await self._repo.find_organization_by_join_secret(secret)
        if organization is None or not organization.is_active:
            self._rate_limiter.record_failure(client_key, "join link")
            raise NotFound(
                "Ce lien n'est plus valide : demandez le nouveau à votre organisation", code="expired_link"
            )
        return organization


class GetJoinPreviewQuery:
    """What a join link shows before logging in."""

    def __init__(self, repo: OrganizationRepository, rate_limiter: RateLimiter, links: LogoLinks):
        self._link = _JoinLink(repo, rate_limiter)
        self._links = links

    async def execute(self, client_key: str, secret: str) -> PublicOrganizationResponse:
        organization = await self._link.find(client_key, secret)
        return to_public_organization_response(organization, self._links)


class JoinOrganizationCommand:
    """The new member has no role: they wait for an admin to give them one. Except in a sandbox."""

    def __init__(self, repo: OrganizationRepository, members: OrganizationMembers, rate_limiter: RateLimiter):
        self._link = _JoinLink(repo, rate_limiter)
        self._members = members

    async def execute(self, client_key: str, secret: str, user_id: uuid.UUID) -> JoinedOrganizationResponse:
        organization = await self._link.find(client_key, secret)
        await self._members.join(organization, user_id)
        _logger.info("User %s joined organization %s", user_id, organization.slug)
        return JoinedOrganizationResponse(slug=organization.slug)
