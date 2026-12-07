from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class IdpUserInfo:
    sub: str
    email: str
    name: str = ""
    surname: str = ""


class IdentityProvider(ABC):
    @abstractmethod
    async def authenticate(self, email: str, password: str) -> IdpUserInfo | None:
        """Verify credentials. Returns None when they are wrong."""
