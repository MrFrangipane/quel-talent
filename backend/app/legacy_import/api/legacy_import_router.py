from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, UploadFile

from app.associations.domain.models.association import Association
from app.identity.dependencies import require_superuser
from app.identity.domain.models.user import User
from app.legacy_import.application.commands.import_legacy_backup import ImportLegacyBackupCommand
from app.legacy_import.application.dto.legacy_import_dto import (
    LegacyImportResponse,
    to_legacy_import_response,
)
from app.legacy_import.dependencies import (
    get_legacy_data_store,
    get_legacy_user_directory,
    get_target_association,
    get_upload_root,
)
from app.legacy_import.domain.services.ports import LegacyDataStore, LegacyUserDirectory
from app.legacy_import.infrastructure.files.zip_legacy_backup_archive import ZipLegacyBackupArchive

router = APIRouter()


@router.post(
    "/admin/associations/{association_id}/legacy-import",
    response_model=LegacyImportResponse,
    operation_id="import_legacy_backup",
)
async def import_legacy_backup(
    file: Annotated[UploadFile, File(description="Backup zip of the legacy app")],
    _: Annotated[User, Depends(require_superuser)],
    target: Annotated[Association, Depends(get_target_association)],
    store: Annotated[LegacyDataStore, Depends(get_legacy_data_store)],
    users: Annotated[LegacyUserDirectory, Depends(get_legacy_user_directory)],
    upload_root: Annotated[Path, Depends(get_upload_root)],
):
    """Replace every event, proof, report, team and survey of the association with those of a legacy
    app backup (zip with `database.sql` and `uploads.zip`). Users, proof states and the other
    associations are kept. All or nothing."""
    # The upload is spooled to a temporary file by Starlette: the zip is read from there, not memory.
    with ZipLegacyBackupArchive(file.file, upload_root) as archive:
        report = await ImportLegacyBackupCommand(store, users).execute(archive)
    return to_legacy_import_response(report)
