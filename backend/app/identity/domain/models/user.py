import uuid
from dataclasses import dataclass, field
from enum import StrEnum


class Role(StrEnum):
    STAFF = "staff"  # association member: submits expenses, manages events
    ACCOUNTANT = "accountant"  # treasurer: reviews expenses, incomes, budgets, reports
    ADMIN = "admin"  # configuration and user management; passes every role check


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
    def display_name(self) -> str:
        return f"{self.name} {self.surname}".strip() or self.email

    def has_any_role(self, *roles: Role) -> bool:
        """Admins pass every check; otherwise the user needs at least one of `roles`."""
        return Role.ADMIN in self.roles or any(role in self.roles for role in roles)
