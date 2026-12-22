from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

# Rows of the legacy database, by legacy table name, as read from its dump.
LegacyTables = dict[str, list[dict[str, Any]]]

# Rows to write in the new database, by new table name, in insertion order.
TargetRows = dict[str, list[dict[str, Any]]]

# Last Alembic revision of the legacy app: the import is written for this schema.
SUPPORTED_LEGACY_REVISION = "338838c1da00"


@dataclass(frozen=True)
class LegacyReportFile:
    filename: str  # as served once restored
    total: Decimal | None  # the TOTAL printed in the PDF, None when unreadable


@dataclass(frozen=True)
class RestoredUploads:
    files: int
    skipped: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class LegacyImportReport:
    legacy_commit: str
    legacy_revision: str
    rows: dict[str, int]  # new table name → rows imported
    users_created: int
    files_restored: int
    warnings: list[str]
