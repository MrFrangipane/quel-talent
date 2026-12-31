from pathlib import Path
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.organizations.application.queries.get_public_organization import GetPublicOrganizationQuery
from app.organizations.domain.repositories.organization_repository import OrganizationRepository
from app.organizations.domain.repositories.service_accounts_repository import ServiceAccountsRepository
from app.organizations.domain.services.logos import LogoLinks, LogoPreparer, LogoStorage
from app.organizations.infrastructure.files.local_logo_storage import LocalLogoStorage
from app.organizations.infrastructure.files.pillow_logo_preparer import PillowLogoPreparer
from app.organizations.infrastructure.gateways.organization_ticketing_catalog import (
    HelloAssoCatalogs,
    OrganizationTicketingCatalog,
)
from app.organizations.infrastructure.persistence.sqlalchemy_organization_repository import (
    SqlAlchemyOrganizationRepository,
)
from app.organizations.infrastructure.persistence.sqlalchemy_service_accounts_repository import (
    SqlAlchemyServiceAccountsRepository,
)
from app.shared.dependencies import get_db_session, get_secret_cipher
from app.shared.domain.services.secret_cipher import SecretCipher
from app.shared.domain.services.ticketing_catalog import TicketingCatalog
from app.shared.persistence.organization_scope import current_organization_id


async def get_organization_repo(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> OrganizationRepository:
    return SqlAlchemyOrganizationRepository(session)


async def get_service_accounts_repo(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    cipher: Annotated[SecretCipher, Depends(get_secret_cipher)],
) -> ServiceAccountsRepository:
    return SqlAlchemyServiceAccountsRepository(session, cipher)


_helloasso_catalogs = HelloAssoCatalogs(
    settings.helloasso_domain, settings.helloasso_cache_seconds, use_demo=settings.uses_demo_ticketing
)


async def get_ticketing_catalog(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    organizations: Annotated[OrganizationRepository, Depends(get_organization_repo)],
    accounts: Annotated[ServiceAccountsRepository, Depends(get_service_accounts_repo)],
) -> TicketingCatalog:
    return OrganizationTicketingCatalog(
        organizations, accounts, _helloasso_catalogs, lambda: current_organization_id(session)
    )


def get_logo_preparer() -> LogoPreparer:
    return PillowLogoPreparer()


def get_logo_storage() -> LogoStorage:
    return LocalLogoStorage(Path(settings.upload_path))


def get_logo_links() -> LogoLinks:
    return LogoLinks(settings.home_url, settings.logo_url)


async def get_public_organization(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    repo: Annotated[OrganizationRepository, Depends(get_organization_repo)],
    links: Annotated[LogoLinks, Depends(get_logo_links)],
) -> GetPublicOrganizationQuery:
    return GetPublicOrganizationQuery(repo, links, lambda: current_organization_id(session))
