import logging

from app.identity.domain.models.role import Role
from app.identity.domain.models.user import User
from app.identity.domain.services.identity_provider import IdentityProvider

_logger = logging.getLogger(__name__)


async def copy_legacy_roles(identity_provider: IdentityProvider, user: User) -> None:
    """Add the roles the legacy app assigned in the IdP. Unknown IdP roles are ignored.

    Done once, when the user is provisioned: afterwards roles are managed in the database, so a role
    revoked here must not come back from the IdP."""
    for idp_role in await identity_provider.get_legacy_roles(user.idp_sub):
        role = Role._value2member_map_.get(idp_role.name.strip().lower())
        if role is None:
            _logger.warning("Ignoring unknown IdP role %r of user %s", idp_role.name, user.id)
        else:
            user.roles.add(Role(role))
    if user.roles:
        _logger.info("User %s starts with roles %s", user.id, sorted(user.roles))
