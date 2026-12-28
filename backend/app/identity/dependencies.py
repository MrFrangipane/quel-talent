import logging
from collections.abc import Callable, Coroutine
from functools import cache
from typing import Annotated, Any

from fastapi import Depends, HTTPException, status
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
from app.shared.dependencies import get_db_session

_logger = logging.getLogger(__name__)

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


async def get_optional_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    repo: Annotated[UserRepository, Depends(get_user_repo)],
    token_service: Annotated[TokenService, Depends(get_token_service)],
) -> User | None:
    """The authenticated user, or None for anonymous requests (public survey endpoints)."""
    if credentials is None:
        return None
    user_id = token_service.decode_token(credentials.credentials)
    if user_id is None:
        return None
    user = await repo.find_user_by_id(user_id)
    return user if user and user.is_active else None


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    repo: Annotated[UserRepository, Depends(get_user_repo)],
    token_service: Annotated[TokenService, Depends(get_token_service)],
) -> User:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise unauthorized
    user_id = token_service.decode_token(credentials.credentials)
    if user_id is None:
        raise unauthorized
    user = await repo.find_user_by_id(user_id)
    if user is None or not user.is_active:
        raise unauthorized
    return user


@cache  # one guard per permission: FastAPI runs a dependency once per request
def require_permission(permission: Permission) -> Callable[..., Coroutine[Any, Any, User]]:
    """Guard factory: the user needs a role that gives `permission`."""

    async def guard(current_user: Annotated[User, Depends(get_current_user)]) -> User:
        if not current_user.can(permission):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
        return current_user

    guard.permission = permission  # read by tests/test_openapi.py
    return guard
