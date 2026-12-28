from datetime import timedelta
from pathlib import Path
from typing import Annotated

from fastapi import Depends, HTTPException, Query, status

from app.config import settings
from app.identity.dependencies import get_user_repo
from app.identity.domain.models.permission import Permission
from app.identity.domain.models.user import User
from app.identity.domain.repositories.user_repository import UserRepository
from app.maintenance.domain.services.ports import BackupBundler, DatabaseDumper, DownloadLinkSigner
from app.maintenance.infrastructure.database_dumpers import database_dumper_for
from app.maintenance.infrastructure.jwt_download_link_signer import JwtDownloadLinkSigner
from app.maintenance.infrastructure.zip_backup_bundler import ZipBackupBundler

# Only needs to cover the time between the click and the browser following the link.
DOWNLOAD_LINK_LIFETIME = timedelta(minutes=2)


def get_database_dumper() -> DatabaseDumper:
    return database_dumper_for(settings.database_url)


def get_backup_bundler() -> BackupBundler:
    """Uploads come from the folder LocalDocumentStorage serves proofs and expense reports from."""
    return ZipBackupBundler(Path(settings.upload_path))


def get_download_link_signer() -> DownloadLinkSigner:
    return JwtDownloadLinkSigner(settings.secret_key, DOWNLOAD_LINK_LIFETIME)


async def require_admin_download_link(
    token: Annotated[str, Query(description="Token from `create_backup_link`")],
    signer: Annotated[DownloadLinkSigner, Depends(get_download_link_signer)],
    repo: Annotated[UserRepository, Depends(get_user_repo)],
) -> User:
    """Auth for links followed by the browser itself (no Authorization header): the signed token,
    and its user must still be active and allowed to."""
    user_id = signer.verify(token)
    user = await repo.find_user_by_id(user_id) if user_id else None
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Lien de téléchargement expiré")
    if not user.can(Permission.MANAGE_DATA):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
    return user
