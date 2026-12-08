import uuid
from dataclasses import dataclass
from datetime import datetime

from app.maintenance.domain.services.ports import DownloadLinkSigner


@dataclass(frozen=True)
class BackupLink:
    token: str
    expires_at: datetime


class CreateBackupLinkCommand:
    def __init__(self, signer: DownloadLinkSigner):
        self.signer = signer

    async def execute(self, user_id: uuid.UUID) -> BackupLink:
        token, expires_at = self.signer.sign(user_id)
        return BackupLink(token, expires_at)
