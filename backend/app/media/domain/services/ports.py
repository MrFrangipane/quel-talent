from abc import ABC, abstractmethod
from dataclasses import dataclass

from app.media.domain.models.media_file import MediaFile


@dataclass(frozen=True)
class PreparedMedia:
    """What is stored for an upload."""

    content: bytes
    media_type: str
    extension: str  # ".jpg"
    width: int | None = None
    height: int | None = None


class MediaPreparer(ABC):
    @abstractmethod
    async def prepare(self, content: bytes) -> PreparedMedia:
        """The upload made ready for emails: images at a reasonable size, without their metadata (a photo may
        say where it was taken). The type comes from the content, not the name. Raises
        `BusinessRuleViolation` when it is neither an image nor a PDF, or cannot be read."""


class MediaStorage(ABC):
    @abstractmethod
    async def store(self, token: str, content: bytes) -> None:
        """Save the content of a file."""

    @abstractmethod
    async def read(self, token: str) -> bytes | None:
        """The content of a file, None when missing."""

    @abstractmethod
    async def delete(self, token: str) -> None:
        """Remove a file, if it exists."""


class MediaUsage(ABC):
    """Anti-corruption port onto what can show a file: an edition's or a team's content, a template."""

    @abstractmethod
    async def occurrence_exists(self, occurrence_id: int) -> bool:
        """False when it was deleted too."""

    @abstractmethod
    async def users_of(self, file: MediaFile) -> list[str]:
        """What shows the file, to tell the user: `l'équipe Rouge`, `le modèle Annonce`."""
