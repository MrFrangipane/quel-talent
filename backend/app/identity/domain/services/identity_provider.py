from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class IdpUserInfo:
    sub: str
    email: str
    name: str = ""
    surname: str = ""


@dataclass(frozen=True)
class IdpRole:
    id: str
    name: str


class IdentityProvider(ABC):
    @abstractmethod
    async def authenticate(self, email: str, password: str) -> IdpUserInfo | None:
        """Verify credentials. Returns None when they are wrong."""

    @abstractmethod
    def google_authorize_url(self, redirect_uri: str, state: str) -> str:
        """Where to send the browser to sign in with Google (authorization code flow).

        May be relative to the API's base URL (the mock serves its own consent page)."""

    @abstractmethod
    async def exchange_code(self, code: str, redirect_uri: str) -> IdpUserInfo | None:
        """Trade the authorization code received on `redirect_uri` for the user's identity.
        Returns None when the code is invalid or expired."""

    @abstractmethod
    async def get_user_profile(self, sub: str) -> IdpUserInfo | None:
        """Email and names of an IdP account, without its credentials (to provision users of the
        legacy app who have not logged in yet). Returns None when unknown or unreadable."""

    @abstractmethod
    async def get_legacy_roles(self, sub: str) -> list[IdpRole]:
        """Roles assigned to the user in the IdP by the legacy app, copied to the database when the
        user is first provisioned. Returns [] when there are none or they cannot be read."""
