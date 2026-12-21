from app.identity.application.commands.provision_legacy_users import ProvisionLegacyUsersCommand
from app.identity.domain.repositories.user_repository import UserRepository
from app.identity.domain.services.identity_provider import IdentityProvider
from app.legacy_import.domain.services.ports import LegacyUserDirectory, ResolvedUsers


class IdentityLegacyUserDirectory(LegacyUserDirectory):
    """Adapter onto the identity context, which owns users."""

    def __init__(self, repo: UserRepository, identity_provider: IdentityProvider):
        self._command = ProvisionLegacyUsersCommand(repo, identity_provider)

    async def resolve(self, subs: set[str]) -> ResolvedUsers:
        provisioned = await self._command.execute(subs)
        return ResolvedUsers(
            user_ids=provisioned.user_ids,
            created=provisioned.created,
            without_profile=provisioned.without_profile,
        )
