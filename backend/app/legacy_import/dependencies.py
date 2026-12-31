from pathlib import Path
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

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
from app.organizations.dependencies import get_organization_repo
from app.organizations.domain.models.organization import Organization
from app.organizations.domain.repositories.organization_repository import OrganizationRepository
from app.shared.dependencies import get_db_session
from app.shared.domain.errors import BusinessRuleViolation, NotFound
from app.shared.persistence.organization_scope import enter_organization


async def get_target_organization(
    organization_id: int,
    _: Annotated[User, Depends(require_superuser)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    repo: Annotated[OrganizationRepository, Depends(get_organization_repo)],
) -> Organization:
    """The organization of the address, which receives the data: the session only sees and writes its rows."""
    organization = await repo.find_organization_by_id(organization_id)
    if organization is None:
        raise NotFound("Organization not found")
    if organization.is_sandbox:
        raise BusinessRuleViolation(
            "Un bac à sable ne reçoit pas de vraies données : choisissez une autre organisation"
        )
    enter_organization(session, organization.id)
    return organization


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
