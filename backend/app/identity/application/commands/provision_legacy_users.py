import logging
import uuid
from dataclasses import dataclass

from app.identity.application.legacy_roles import copy_legacy_roles
from app.identity.domain.models.user import User
from app.identity.domain.repositories.user_repository import UserRepository
from app.identity.domain.services.identity_provider import IdentityProvider

_logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ProvisionedUsers:
    user_ids: dict[str, uuid.UUID]  # IdP subject → local user id
    created: int
    without_profile: int  # created without a profile: the IdP could not provide one


class ProvisionLegacyUsersCommand:
    """Local users for the IdP subjects the legacy app referenced (proof owners, department chiefs).

    Existing users (same IdP subject) are reused untouched. Missing ones are created with the profile
    and legacy roles read from the IdP when it can provide them; otherwise with an empty profile,
    filled in at their first login. They log in as usual afterwards since the IdP subject matches."""

    def __init__(self, repo: UserRepository, identity_provider: IdentityProvider):
        self._repo = repo
        self._identity_provider = identity_provider

    async def execute(self, subs: set[str]) -> ProvisionedUsers:
        user_ids: dict[str, uuid.UUID] = {}
        created = 0
        without_profile = 0
        for sub in sorted(subs):
            user = await self._repo.find_user_by_idp_sub(sub)
            if user is None:
                profile = await self._identity_provider.get_user_profile(sub)
                user = User(
                    idp_sub=sub,
                    email=profile.email if profile else "",
                    name=profile.name if profile else "",
                    surname=profile.surname if profile else "",
                )
                if profile is None:
                    without_profile += 1
                await copy_legacy_roles(self._identity_provider, user)
                user = await self._repo.save_user(user)
                created += 1
                _logger.info("Provisioned legacy user %s for %s", user.id, sub)
            user_ids[sub] = user.id
        return ProvisionedUsers(user_ids=user_ids, created=created, without_profile=without_profile)
