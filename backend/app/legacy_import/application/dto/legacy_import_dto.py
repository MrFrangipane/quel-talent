from pydantic import BaseModel

from app.legacy_import.domain.models.legacy_import import LegacyImportReport


class LegacyImportResponse(BaseModel):
    legacy_commit: str
    legacy_revision: str
    rows: dict[str, int]  # table → rows imported
    users_created: int
    files_restored: int
    warnings: list[str]


def to_legacy_import_response(report: LegacyImportReport) -> LegacyImportResponse:
    return LegacyImportResponse(
        legacy_commit=report.legacy_commit,
        legacy_revision=report.legacy_revision,
        rows=report.rows,
        users_created=report.users_created,
        files_restored=report.files_restored,
        warnings=report.warnings,
    )
