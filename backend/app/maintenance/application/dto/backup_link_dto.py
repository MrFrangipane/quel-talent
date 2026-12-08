from datetime import datetime

from pydantic import BaseModel

from app.maintenance.application.commands.create_backup_link import BackupLink

DOWNLOAD_PATH = "/api/v1/admin/backup/download"


class BackupLinkResponse(BaseModel):
    url: str  # relative to the API root: prefix it with the API's origin
    expires_at: datetime


def to_backup_link_response(link: BackupLink) -> BackupLinkResponse:
    return BackupLinkResponse(url=f"{DOWNLOAD_PATH}?token={link.token}", expires_at=link.expires_at)
