import logging

from app.identity.application.dto.identity_dto import TokenResponse
from app.identity.domain.models.user import Role, User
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
                roles={Role.ADMIN, Role.STAFF, Role.ACCOUNTANT} if is_first_user else set(),
            )
            _logger.info("Provisioning user %s (first user: %s)", user.id, is_first_user)
            # Once only: afterwards roles are managed in the database, so a role revoked here must
            # not come back from the IdP at the next login.
            await self._copy_legacy_roles(user)
        elif user.email != info.email:
            user.email = info.email

        if not user.is_active:
            raise PermissionDenied("Compte désactivé")

        user = await self._repo.save_user(user)
        token = self._token_service.create_access_token(user.id, sorted(user.roles))
        return TokenResponse(access_token=token)

    async def _copy_legacy_roles(self, user: User) -> None:
        """Add the roles the legacy app assigned in the IdP. Unknown IdP roles are ignored."""
        for idp_role in await self._identity_provider.get_legacy_roles(user.idp_sub):
            role = Role._value2member_map_.get(idp_role.name.strip().lower())
            if role is None:
                _logger.warning("Ignoring unknown IdP role %r of user %s", idp_role.name, user.id)
            else:
                user.roles.add(Role(role))
        if user.roles:
            _logger.info("User %s starts with roles %s", user.id, sorted(user.roles))
