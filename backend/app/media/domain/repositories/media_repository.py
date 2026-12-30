from abc import ABC, abstractmethod

from app.media.domain.models.media_file import MediaFile


class MediaRepository(ABC):
    @abstractmethod
    async def get_files(self, edition_id: int) -> list[MediaFile]:
        """Files of an edition, the latest first."""

    @abstractmethod
    async def get_all_files(self) -> list[MediaFile]:
        """Files of every edition."""

    @abstractmethod
    async def find_file_by_id(self, file_id: int) -> MediaFile | None:
        """Return a file by id."""

    @abstractmethod
    async def find_file_by_token(self, token: str) -> MediaFile | None:
        """Return a file by the token of its public address, whatever its organization."""

    @abstractmethod
    async def add_file(self, file: MediaFile) -> MediaFile:
        """Insert."""

    @abstractmethod
    async def delete_file(self, file_id: int) -> None:
        """Delete a file's row."""
