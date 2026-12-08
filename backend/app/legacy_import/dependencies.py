from pathlib import Path
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.identity.dependencies import get_identity_provider, get_user_repo
from app.identity.domain.repositories.user_repository import UserRepository
from app.identity.domain.services.identity_provider import IdentityProvider
from app.legacy_import.domain.services.ports import LegacyDataStore, LegacyUserDirectory
from app.legacy_import.infrastructure.gateways.identity_legacy_user_directory import (
    IdentityLegacyUserDirectory,
)
from app.legacy_import.infrastructure.persistence.sqlalchemy_legacy_data_store import (
    SqlAlchemyLegacyDataStore,
)
from app.shared.dependencies import get_db_session


async def get_legacy_data_store(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> LegacyDataStore:
    return SqlAlchemyLegacyDataStore(session)


async def get_legacy_user_directory(
    repo: Annotated[UserRepository, Depends(get_user_repo)],
    identity_provider: Annotated[IdentityProvider, Depends(get_identity_provider)],
) -> LegacyUserDirectory:
    return IdentityLegacyUserDirectory(repo, identity_provider)


def get_upload_root() -> Path:
    """Where restored upload folders go: the folder LocalDocumentStorage serves proofs from."""
    return Path(settings.upload_path)
