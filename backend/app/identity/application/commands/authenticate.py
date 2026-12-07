import logging

from app.identity.application.dto.identity_dto import TokenResponse
from app.identity.domain.models.user import Role, User
from app.identity.domain.repositories.user_repository import UserRepository
from app.identity.domain.services.identity_provider import IdentityProvider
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
        if info is None:
            return None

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
        elif user.email != info.email:
            user.email = info.email

        if not user.is_active:
            raise PermissionDenied("Compte désactivé")

        user = await self._repo.save_user(user)
        token = self._token_service.create_access_token(user.id, sorted(user.roles))
        return TokenResponse(access_token=token)
