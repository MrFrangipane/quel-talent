from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from app.identity.dependencies import require_permission
from app.identity.domain.models.permission import Permission
from app.identity.domain.models.user import User
from app.maintenance.application.commands.create_backup_link import CreateBackupLinkCommand
from app.maintenance.application.dto.backup_link_dto import (
    DOWNLOAD_PATH,
    BackupLinkResponse,
    to_backup_link_response,
)
from app.maintenance.application.queries.download_backup import DownloadBackupQuery
from app.maintenance.dependencies import (
    get_backup_bundler,
    get_database_dumper,
    get_download_link_signer,
    require_admin_download_link,
)
from app.maintenance.domain.services.ports import BackupBundler, DatabaseDumper, DownloadLinkSigner

router = APIRouter()


@router.post("/admin/backup/link", response_model=BackupLinkResponse, operation_id="create_backup_link")
async def create_backup_link(
    current_user: Annotated[User, Depends(require_permission(Permission.MANAGE_DATA))],
    signer: Annotated[DownloadLinkSigner, Depends(get_download_link_signer)],
):
    """A download link for a full backup, valid for two minutes: the browser follows it itself, so
    the file goes straight to disk instead of through the page's memory."""
    return to_backup_link_response(await CreateBackupLinkCommand(signer).execute(current_user.id))


@router.get(
    DOWNLOAD_PATH.removeprefix("/api/v1"),
    response_class=StreamingResponse,
    responses={200: {"content": {"application/zip": {}}}},
    operation_id="download_backup",
)
async def download_backup(
    _: Annotated[User, Depends(require_admin_download_link)],
    dumper: Annotated[DatabaseDumper, Depends(get_database_dumper)],
    bundler: Annotated[BackupBundler, Depends(get_backup_bundler)],
):
    """Zip of the database dump (`database.sql`, restorable with `psql`; `database.sqlite` in
    development) and every uploaded file (`uploads/...`), streamed while it is produced."""
    download = await DownloadBackupQuery(dumper, bundler).execute()
    return StreamingResponse(
        download.chunks,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{download.filename}"'},
    )
