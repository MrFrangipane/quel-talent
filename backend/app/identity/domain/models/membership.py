from dataclasses import dataclass

from app.associations.domain.models.association import Association
from app.identity.domain.models.permission import Permission, permissions_of
from app.identity.domain.models.role import Role


@dataclass(frozen=True)
class Membership:
    """One of the associations a user belongs to, and their roles there. Someone who just joined has none."""

    association: Association
    roles: frozenset[Role]
    is_active: bool = True

    @property
    def is_open(self) -> bool:
        return self.is_active and self.association.is_active

    @property
    def permissions(self) -> frozenset[Permission]:
        return permissions_of(self.roles)
