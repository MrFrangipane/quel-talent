import uuid
from abc import ABC, abstractmethod


class TokenService(ABC):
    @abstractmethod
    def create_access_token(self, user_id: uuid.UUID, roles: list[str]) -> str:
        """Issue a signed access token whose subject is the local user id."""

    @abstractmethod
    def decode_token(self, token: str) -> uuid.UUID | None:
        """Return the user id of a valid token, None if invalid or expired."""
