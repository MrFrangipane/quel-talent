from abc import ABC, abstractmethod
from datetime import date
from decimal import Decimal

from app.erasure.domain.models.organization_files import OrganizationFiles
from app.erasure.domain.services.ports import FileRemover


class SandboxFiles(FileRemover):
    @property
    @abstractmethod
    def stored(self) -> OrganizationFiles:
        """What was stored since the beginning of the request."""


class SamplePapers(ABC):
    """The images and documents of the sample data."""

    @abstractmethod
    async def receipt(self, shop: str, day: date, label: str, amount: Decimal) -> bytes:
        """The photo (JPEG) of a till receipt."""

    @abstractmethod
    async def invoice(self, shop: str, day: date, label: str, amount: Decimal) -> bytes:
        """A PDF."""

    @abstractmethod
    async def picture(self, name: str) -> bytes:
        """One of the illustrations of `resources/sandbox`."""
