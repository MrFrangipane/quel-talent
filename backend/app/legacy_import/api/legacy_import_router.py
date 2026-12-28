from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, UploadFile

from app.identity.dependencies import require_permission
from app.identity.domain.models.permission import Permission
from app.identity.domain.models.user import User
from app.legacy_import.application.commands.import_legacy_backup import ImportLegacyBackupCommand
from app.legacy_import.application.dto.legacy_import_dto import (
    LegacyImportResponse,
    to_legacy_import_response,
)
from app.legacy_import.dependencies import get_legacy_data_store, get_legacy_user_directory, get_upload_root
from app.legacy_import.domain.services.ports import LegacyDataStore, LegacyUserDirectory
from app.legacy_import.infrastructure.files.zip_legacy_backup_archive import ZipLegacyBackupArchive

router = APIRouter()


@router.post("/admin/legacy-import", response_model=LegacyImportResponse, operation_id="import_legacy_backup")
async def import_legacy_backup(
    file: Annotated[UploadFile, File(description="Backup zip of the legacy app")],
    _: Annotated[User, Depends(require_permission(Permission.MANAGE_DATA))],
    store: Annotated[LegacyDataStore, Depends(get_legacy_data_store)],
    users: Annotated[LegacyUserDirectory, Depends(get_legacy_user_directory)],
    upload_root: Annotated[Path, Depends(get_upload_root)],
):
    """Replace every event, proof, report, team and survey with those of a legacy app backup (zip with
    `database.sql` and `uploads.zip`). Users and proof states are kept. All or nothing."""
    # The upload is spooled to a temporary file by Starlette: the zip is read from there, not memory.
    with ZipLegacyBackupArchive(file.file, upload_root) as archive:
        report = await ImportLegacyBackupCommand(store, users).execute(archive)
    return to_legacy_import_response(report)
