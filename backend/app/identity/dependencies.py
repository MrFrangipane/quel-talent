import logging
from collections.abc import Callable, Coroutine
from functools import cache
from typing import Annotated, Any

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.associations.dependencies import get_association_repo
from app.associations.domain.models.association import Association
from app.associations.domain.repositories.association_repository import AssociationRepository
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
from app.shared.dependencies import get_db_session
from app.shared.persistence.association_scope import enter_association

_logger = logging.getLogger(__name__)

ASSOCIATION_HEADER = "X-Association"  # its slug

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
    """The account, whatever the association: it has no role. Most routes need `require_permission`."""
    user_id = token_service.decode_token(credentials.credentials) if credentials else None
    user = await repo.find_user_by_id(user_id) if user_id else None
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


async def get_current_association(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],  # first: outsiders learn nothing
    session: Annotated[AsyncSession, Depends(get_db_session)],
    associations: Annotated[AssociationRepository, Depends(get_association_repo)],
) -> Association:
    """The association the page is about, which the frontend sends in a header. The user must be a member of
    it. From here on, the database session only sees its data."""
    # Read by hand: declared as a parameter, every method of the generated API client would ask for it.
    slug = request.headers.get(ASSOCIATION_HEADER)
    if not slug:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=f"{ASSOCIATION_HEADER} header missing"
        )
    association = await associations.find_association_by_slug(slug)
    if association is not None and association.is_active:
        enter_association(session, association.id)
        member = await SqlAlchemyUserRepository(session).find_member(current_user.id)
        if member is not None and member.is_active:
            return association
    # The same answer whether it exists or not.
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN, detail="Vous n'avez pas accès à cette association"
    )


async def get_current_member(
    current_user: Annotated[User, Depends(get_current_user)],
    _: Annotated[Association, Depends(get_current_association)],
    repo: Annotated[UserRepository, Depends(get_user_repo)],
) -> User:
    """The user, with their roles in the association of the request."""
    return await repo.find_member(current_user.id)


@cache  # one guard per permission: FastAPI runs a dependency once per request
def require_permission(permission: Permission) -> Callable[..., Coroutine[Any, Any, User]]:
    """Guard factory: the user needs a role that gives `permission` in the association of the request."""

    async def guard(member: Annotated[User, Depends(get_current_member)]) -> User:
        if not member.can(permission):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
        return member

    guard.permission = permission  # read by tests/test_openapi.py
    return guard


async def require_superuser(current_user: Annotated[User, Depends(get_current_user)]) -> User:
    """For what concerns the whole server. Gives access to no association's data."""
    if not current_user.is_superuser:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
    return current_user
