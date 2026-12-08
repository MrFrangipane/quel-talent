import uuid
from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from datetime import datetime
from pathlib import Path


class DatabaseDumper(ABC):
    @abstractmethod
    async def dump(self, target: Path) -> str:
        """Write a full copy of the database to `target`; return its name in the bundle
        (`database.sql`, `database.sqlite`)."""


class BackupBundler(ABC):
    @abstractmethod
    def stream(self, database_file: Path, database_name: str) -> AsyncIterator[bytes]:
        """The bundle (database copy + every uploaded file), produced while it is sent."""


class DownloadLinkSigner(ABC):
    @abstractmethod
    def sign(self, user_id: uuid.UUID) -> tuple[str, datetime]:
        """A short-lived token allowing `user_id` to download a backup, and its expiry."""

    @abstractmethod
    def verify(self, token: str) -> uuid.UUID | None:
        """The user the token was issued to, or None when it is invalid or expired."""
