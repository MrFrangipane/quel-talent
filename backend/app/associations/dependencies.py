from pathlib import Path
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.associations.application.queries.get_public_association import GetPublicAssociationQuery
from app.associations.domain.repositories.association_repository import AssociationRepository
from app.associations.domain.repositories.service_accounts_repository import ServiceAccountsRepository
from app.associations.domain.services.logos import LogoLinks, LogoPreparer, LogoStorage
from app.associations.infrastructure.files.local_logo_storage import LocalLogoStorage
from app.associations.infrastructure.files.pillow_logo_preparer import PillowLogoPreparer
from app.associations.infrastructure.gateways.association_ticketing_catalog import (
    AssociationTicketingCatalog,
    HelloAssoCatalogs,
)
from app.associations.infrastructure.persistence.sqlalchemy_association_repository import (
    SqlAlchemyAssociationRepository,
)
from app.associations.infrastructure.persistence.sqlalchemy_service_accounts_repository import (
    SqlAlchemyServiceAccountsRepository,
)
from app.config import settings
from app.shared.dependencies import get_db_session, get_secret_cipher
from app.shared.domain.services.secret_cipher import SecretCipher
from app.shared.domain.services.ticketing_catalog import TicketingCatalog
from app.shared.persistence.association_scope import current_association_id


async def get_association_repo(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> AssociationRepository:
    return SqlAlchemyAssociationRepository(session)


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
    accounts: Annotated[ServiceAccountsRepository, Depends(get_service_accounts_repo)],
) -> TicketingCatalog:
    return AssociationTicketingCatalog(accounts, _helloasso_catalogs, lambda: current_association_id(session))


def get_logo_preparer() -> LogoPreparer:
    return PillowLogoPreparer()


def get_logo_storage() -> LogoStorage:
    return LocalLogoStorage(Path(settings.upload_path))


def get_logo_links() -> LogoLinks:
    return LogoLinks(settings.home_url, settings.logo_url)


async def get_public_association(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    repo: Annotated[AssociationRepository, Depends(get_association_repo)],
    links: Annotated[LogoLinks, Depends(get_logo_links)],
) -> GetPublicAssociationQuery:
    return GetPublicAssociationQuery(repo, links, lambda: current_association_id(session))
