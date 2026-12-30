from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import StrEnum

IMAGE_MEDIA_TYPE = "image/webp"  # of every stored image


class ImageSize(StrEnum):
    """A moodboard shows hundreds of images: small ones, until someone zooms in."""

    SMALL = "small"
    LARGE = "large"


@dataclass(frozen=True)
class PreparedImage:
    small: bytes
    large: bytes


class ImagePreparer(ABC):
    @abstractmethod
    async def prepare(self, content: bytes) -> PreparedImage:
        """The upload in both sizes, without its metadata (a photo may say where it was taken). Raises
        `BusinessRuleViolation` when it is not an image, or cannot be read."""


class ImageStorage(ABC):
    @abstractmethod
    async def store(self, token: str, image: PreparedImage) -> None:
        """Save both sizes."""

    @abstractmethod
    async def read(self, token: str, size: ImageSize) -> bytes | None:
        """None when missing."""

    @abstractmethod
    async def delete(self, token: str) -> None:
        """Remove both sizes, if they exist."""
