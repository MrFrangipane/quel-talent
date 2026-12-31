import uuid
from dataclasses import dataclass, field

from app.identity.domain.models.permission import Permission, permissions_of
from app.identity.domain.models.role import Role


def fictional_sub(organization_id: int, key: str = "") -> str:
    """The `idp_sub` of a fictional member of a sandbox: no identity provider gives such a one, so nobody logs
    in as them. Without a key, what they all begin with."""
    return f"sandbox|{organization_id}|{key}"


@dataclass
class User:
    """An account. The same person has one account, whatever the organizations they are a member of.

    `roles` and `is_active` are those of the user in the organization of the request (see `Membership`):
    outside one, there are no roles."""

    idp_sub: str
    email: str
    name: str = ""
    surname: str = ""
    roles: set[Role] = field(default_factory=set)
    is_active: bool = True
    # Creates the organizations and takes backups. Not a role: it gives no permission inside an organization.
    is_superuser: bool = False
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
        return permissions_of(self.roles)

    def can(self, permission: Permission) -> bool:
        return permission in self.permissions
