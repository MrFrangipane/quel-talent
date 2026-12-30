import uuid
from abc import ABC, abstractmethod

from app.identity.domain.models.membership import Membership
from app.identity.domain.models.user import User


class UserRepository(ABC):
    """Accounts, and the members of the organization of the request."""

    # ── Accounts ──────────────────────────────────────────
    @abstractmethod
    async def find_user_by_id(self, user_id: uuid.UUID) -> User | None:
        """Return an account by local id, without any role."""

    @abstractmethod
    async def find_user_by_idp_sub(self, idp_sub: str) -> User | None:
        """Return an account by identity-provider subject, without any role."""

    @abstractmethod
    async def count_users(self) -> int:
        """Number of accounts."""

    @abstractmethod
    async def save_user(self, user: User) -> None:
        """Insert or update the account: roles are saved by `save_member`."""

    @abstractmethod
    async def get_memberships(self, user_id: uuid.UUID) -> list[Membership]:
        """Every organization of a user, ordered by name."""

    # ── Members of the organization of the request ─────────
    @abstractmethod
    async def get_members(self) -> list[User]:
        """Every member with their roles, inactive ones included, ordered by name."""

    @abstractmethod
    async def find_member(self, user_id: uuid.UUID) -> User | None:
        """Return a member with their roles. None for the members of other organizations."""

    @abstractmethod
    async def save_member(self, user: User) -> None:
        """Save the account and its roles, making it a member if it was not."""
