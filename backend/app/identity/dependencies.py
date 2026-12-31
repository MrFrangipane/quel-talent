import logging
from collections.abc import Callable, Coroutine
from functools import cache
from typing import Annotated, Any

from fastapi import Depends, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.identity.domain.models.permission import Permission
from app.identity.domain.models.user import User
from app.identity.domain.repositories.user_repository import UserRepository
from app.identity.domain.services.identity_provider import IdentityProvider
from app.identity.domain.services.token_service import TokenService
from app.identity.infrastructure.auth.auth0_identity_provider import Auth0IdentityProvider
from app.identity.infrastructure.auth.jwt_token_service import JwtTokenService
from app.identity.infrastructure.auth.mock_identity_provider import MockIdentityProvider
from app.identity.infrastructure.persistence.sqlalchemy_user_repository import SqlAlchemyUserRepository
from app.organizations.dependencies import get_organization_repo
from app.organizations.domain.models.organization import Organization
from app.organizations.domain.repositories.organization_repository import OrganizationRepository
from app.organizations.infrastructure.persistence.sqlalchemy_organization_repository import (
    SqlAlchemyOrganizationRepository,
)
from app.shared.dependencies import get_db_session, get_email_sender
from app.shared.domain.services.email_sender import EmailSender
from app.shared.http_errors import ApiError
from app.shared.infrastructure.email.unsent_email_sender import UnsentEmailSender
from app.shared.persistence.organization_scope import enter_organization

_logger = logging.getLogger(__name__)

ORGANIZATION_HEADER = "X-Organization"  # its slug

# ── Adapter selection (at import time) ────────────────────────

if settings.uses_auth0:
    _identity_provider: IdentityProvider = Auth0IdentityProvider(
        domain=settings.auth0_domain,
        client_id=settings.auth0_client_id,
        client_secret=settings.auth0_client_secret,
        audience=settings.auth0_audience,
        realm=settings.auth0_realm,
        google_connection=settings.auth0_google_connection,
        migrate_roles=settings.auth0_migrate_roles,
    )
else:
    _logger.warning("Auth0 is not configured: using the in-memory MockIdentityProvider")
    _identity_provider = MockIdentityProvider()

_token_service: TokenService = JwtTokenService(settings.secret_key, settings.access_token_expire_minutes)


def get_identity_provider() -> IdentityProvider:
    return _identity_provider


def get_token_service() -> TokenService:
    return _token_service


async def get_user_repo(session: Annotated[AsyncSession, Depends(get_db_session)]) -> UserRepository:
    return SqlAlchemyUserRepository(session)


# ── Auth guards ───────────────────────────────────────────────

bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    repo: Annotated[UserRepository, Depends(get_user_repo)],
    token_service: Annotated[TokenService, Depends(get_token_service)],
) -> User:
    """The account, whatever the organization: it has no role. Most routes need `require_permission`."""
    user_id = token_service.decode_token(credentials.credentials) if credentials else None
    user = await repo.find_user_by_id(user_id) if user_id else None
    if user is None:
        raise ApiError(
            status.HTTP_401_UNAUTHORIZED,
            "not_authenticated",
            "Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


async def get_current_organization(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],  # first: outsiders learn nothing
    session: Annotated[AsyncSession, Depends(get_db_session)],
    organizations: Annotated[OrganizationRepository, Depends(get_organization_repo)],
) -> Organization:
    """The organization the page is about, which the frontend sends in a header. The user must be a member of
    it. From here on, the database session only sees its data."""
    # Read by hand: declared as a parameter, every method of the generated API client would ask for it.
    return await _enter_as_member(
        request.headers.get(ORGANIZATION_HEADER), current_user, session, organizations
    )


async def _enter_as_member(
    slug: str | None, user: User, session: AsyncSession, organizations: OrganizationRepository
) -> Organization:
    if not slug:
        raise ApiError(
            status.HTTP_400_BAD_REQUEST, "organization_missing", f"{ORGANIZATION_HEADER} header missing"
        )
    organization = await organizations.find_organization_by_slug(slug)
    if organization is not None and organization.is_active:
        enter_organization(session, organization.id)
        member = await SqlAlchemyUserRepository(session).find_member(user.id)
        if member is not None and member.is_active:
            return organization
    # The same answer whether it exists or not.
    raise ApiError(status.HTTP_403_FORBIDDEN, "not_a_member", "Vous n'avez pas accès à cette organisation")


async def get_organization_email_sender(
    organization: Annotated[Organization, Depends(get_current_organization)],
    email_sender: Annotated[EmailSender, Depends(get_email_sender)],
) -> EmailSender:
    """The emails about an organization go through this one: those of a sandbox do not leave."""
    return UnsentEmailSender(email_sender.send_address) if organization.is_sandbox else email_sender


async def get_current_member(
    current_user: Annotated[User, Depends(get_current_user)],
    _: Annotated[Organization, Depends(get_current_organization)],
    repo: Annotated[UserRepository, Depends(get_user_repo)],
) -> User:
    """The user, with their roles in the organization of the request."""
    return await repo.find_member(current_user.id)


@cache  # one guard per permission: FastAPI runs a dependency once per request
def require_permission(permission: Permission) -> Callable[..., Coroutine[Any, Any, User]]:
    """Guard factory: the user needs a role that gives `permission` in the organization of the request."""

    async def guard(member: Annotated[User, Depends(get_current_member)]) -> User:
        if not member.can(permission):
            raise ApiError(status.HTTP_403_FORBIDDEN, "insufficient_permissions", "Insufficient permissions")
        return member

    guard.permission = permission  # read by tests/test_openapi.py
    return guard


async def find_member_with_permission(
    session: AsyncSession, token: str, slug: str, permission: Permission
) -> User:
    """What `require_permission` does, for a socket: it has no headers, and outlives any session."""
    users = SqlAlchemyUserRepository(session)
    credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
    user = await get_current_user(credentials, users, _token_service)
    await _enter_as_member(slug, user, session, SqlAlchemyOrganizationRepository(session))
    return await require_permission(permission)(await users.find_member(user.id))


async def require_superuser(current_user: Annotated[User, Depends(get_current_user)]) -> User:
    """For what concerns the whole server. Gives access to no organization's data."""
    if not current_user.is_superuser:
        raise ApiError(status.HTTP_403_FORBIDDEN, "insufficient_permissions", "Insufficient permissions")
    return current_user
