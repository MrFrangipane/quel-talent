import logging

from app.identity.application.dto.identity_dto import TokenResponse
from app.identity.application.legacy_roles import copy_legacy_roles
from app.identity.domain.models.role import Role
from app.identity.domain.models.user import User
from app.identity.domain.repositories.user_repository import UserRepository
from app.identity.domain.services.identity_provider import IdentityProvider, IdpUserInfo
from app.identity.domain.services.token_service import TokenService
from app.shared.domain.errors import PermissionDenied

_logger = logging.getLogger(__name__)


class AuthenticateCommand:
    """Verify credentials with the IdP, find or JIT-provision the local user, issue a token."""

    def __init__(
        self, repo: UserRepository, identity_provider: IdentityProvider, token_service: TokenService
    ):
        self._repo = repo
        self._identity_provider = identity_provider
        self._token_service = token_service

    async def execute(self, email: str, password: str) -> TokenResponse | None:
        info = await self._identity_provider.authenticate(email, password)
        return None if info is None else await self._sign_in(info)

    async def execute_with_code(self, code: str, redirect_uri: str) -> TokenResponse | None:
        """Second leg of the authorization code flow (Google sign-in)."""
        info = await self._identity_provider.exchange_code(code, redirect_uri)
        return None if info is None else await self._sign_in(info)

    async def _sign_in(self, info: IdpUserInfo) -> TokenResponse:
        user = await self._repo.find_user_by_idp_sub(info.sub)
        if user is None:
            is_first_user = await self._repo.count_users() == 0
            user = User(
                idp_sub=info.sub,
                email=info.email,
                name=info.name,
                surname=info.surname,
                # The very first user bootstraps the application; others wait for an admin to grant roles.
                roles=set(Role) if is_first_user else set(),
            )
            _logger.info("Provisioning user %s (first user: %s)", user.id, is_first_user)
            await copy_legacy_roles(self._identity_provider, user)
        else:
            user.email = info.email
            if not user.name and not user.surname:
                # Users imported from a legacy backup may lack their names until their first login.
                user.name, user.surname = info.name, info.surname

        if not user.is_active:
            raise PermissionDenied("Compte désactivé")

        user = await self._repo.save_user(user)
        token = self._token_service.create_access_token(user.id, sorted(user.roles))
        return TokenResponse(access_token=token)
