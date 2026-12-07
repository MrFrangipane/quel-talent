import uuid
from abc import ABC, abstractmethod

from app.identity.domain.models.user import User


class UserRepository(ABC):
    @abstractmethod
    async def get_all_users(self) -> list[User]:
        """Every user, ordered by name."""

    @abstractmethod
    async def find_user_by_id(self, user_id: uuid.UUID) -> User | None:
        """Return a user by local id."""

    @abstractmethod
    async def find_user_by_idp_sub(self, idp_sub: str) -> User | None:
        """Return a user by identity-provider subject."""

    @abstractmethod
    async def count_users(self) -> int:
        """Number of users."""

    @abstractmethod
    async def save_user(self, user: User) -> User:
        """Insert or update a user."""
