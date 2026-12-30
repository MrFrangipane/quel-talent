import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass

from app.legacy_import.domain.models.legacy_import import (
    LegacyReportFile,
    LegacyTables,
    RestoredUploads,
    TargetRows,
)


class LegacyBackupArchive(ABC):
    """A backup made by the legacy app: a database dump and its uploads folder."""

    @abstractmethod
    async def read_tables(self) -> LegacyTables:
        """Rows of every table in the database dump."""

    @abstractmethod
    async def legacy_commit(self) -> str:
        """Git commit of the legacy app that made the backup ("" when unknown)."""

    @abstractmethod
    async def report_files(self) -> dict[int, LegacyReportFile]:
        """Expense report PDFs in the backup, by legacy report id."""

    @abstractmethod
    async def restore_uploads(self) -> RestoredUploads:
        """Copy the proofs' folders and the expense report PDFs into the uploads folder."""


class LegacyDataStore(ABC):
    @abstractmethod
    async def proof_state_ids_by_name(self) -> dict[str, int]:
        """Proof states of the new app (kept by the import), by name."""

    @abstractmethod
    async def replace_all(self, rows: TargetRows) -> set[str]:
        """Delete every business row of the organization (users and proof states excepted) and insert `rows`.
        Their ids are kept, except in the tables where another organization already has one of them: returns
        those tables. Raises `BusinessRuleViolation` when another organization uses a survey's address."""


@dataclass(frozen=True)
class ResolvedUsers:
    user_ids: dict[str, uuid.UUID]  # legacy user id (IdP subject) → local user id
    created: int
    without_profile: int  # created with no email nor name, filled in at their first login


class LegacyUserDirectory(ABC):
    @abstractmethod
    async def resolve(self, subs: set[str]) -> ResolvedUsers:
        """Local users for the legacy user ids, created when missing."""
