from pathlib import Path
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.associations.dependencies import get_association_repo
from app.associations.domain.models.association import Association
from app.associations.domain.repositories.association_repository import AssociationRepository
from app.config import settings
from app.identity.dependencies import get_identity_provider, get_user_repo, require_superuser
from app.identity.domain.models.user import User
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
from app.shared.domain.errors import NotFound
from app.shared.persistence.association_scope import enter_association


async def get_target_association(
    association_id: int,
    _: Annotated[User, Depends(require_superuser)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    repo: Annotated[AssociationRepository, Depends(get_association_repo)],
) -> Association:
    """The association of the address, which receives the data: the session only sees and writes its rows."""
    association = await repo.find_association_by_id(association_id)
    if association is None:
        raise NotFound("Association not found")
    enter_association(session, association.id)
    return association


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
