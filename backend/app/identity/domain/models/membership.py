from dataclasses import dataclass

from app.identity.domain.models.permission import Permission, permissions_of
from app.identity.domain.models.role import Role
from app.organizations.domain.models.organization import Organization


@dataclass(frozen=True)
class Membership:
    """One of the organizations a user belongs to, and their roles there. Someone who just joined has none."""

    organization: Organization
    roles: frozenset[Role]
    is_active: bool = True

    @property
    def is_open(self) -> bool:
        return self.is_active and self.organization.is_active

    @property
    def permissions(self) -> frozenset[Permission]:
        return permissions_of(self.roles)
