from abc import ABC, abstractmethod


class LogoPreparer(ABC):
    @abstractmethod
    async def prepare(self, content: bytes) -> bytes:
        """The uploaded image as a PNG of a reasonable size. Raises `BusinessRuleViolation` when it is not
        an image."""


class LogoStorage(ABC):
    """One file per token: a new logo has another address, so nobody keeps seeing the old one."""

    @abstractmethod
    async def store(self, token: str, content: bytes) -> None:
        """Save a logo."""

    @abstractmethod
    async def delete(self, token: str) -> None:
        """Ignored when it is already gone."""

    @abstractmethod
    async def read(self, token: str) -> bytes | None:
        """The PNG of a logo, None when missing."""


class LogoLinks:
    """Public addresses of the logos: pages without an account and emails show them."""

    def __init__(self, home_url: str, default_logo_url: str):
        self._home_url = home_url.rstrip("/")
        self._default_logo_url = default_logo_url

    def url(self, token: str) -> str:
        return f"{self._home_url}/api/v1/public/logos/{token}" if token else self._default_logo_url
