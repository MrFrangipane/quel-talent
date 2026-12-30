import uuid
from dataclasses import dataclass, field

from app.identity.domain.models.permission import ROLE_PERMISSIONS, Permission
from app.identity.domain.models.role import Role


@dataclass
class User:
    idp_sub: str
    email: str
    name: str = ""
    surname: str = ""
    roles: set[Role] = field(default_factory=set)
    is_active: bool = True
    id: uuid.UUID = field(default_factory=uuid.uuid4)

    @property
    def full_name(self) -> str:
        return f"{self.name} {self.surname}".strip()

    @property
    def display_name(self) -> str:
        """An imported user who never logged in may have neither name nor email: part of the id then tells
        them apart."""
        return self.full_name or self.email or f"Compte {self.id.hex[:8]}"

    @property
    def permissions(self) -> frozenset[Permission]:
        """Those of all the user's roles together."""
        return frozenset[Permission]().union(*(ROLE_PERMISSIONS[role] for role in self.roles))

    def can(self, permission: Permission) -> bool:
        return permission in self.permissions
