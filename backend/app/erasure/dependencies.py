from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.erasure.domain.services.ports import FileRemover, OrganizationData
from app.erasure.infrastructure.files.storages_file_remover import StoragesFileRemover
from app.erasure.infrastructure.persistence.sqlalchemy_organization_data import SqlAlchemyOrganizationData
from app.finance.dependencies import get_document_storage
from app.finance.domain.services.document_storage import DocumentStorage
from app.media.dependencies import get_media_storage
from app.media.domain.services.ports import MediaStorage
from app.moodboard.dependencies import get_moodboard_image_storage
from app.moodboard.domain.services.images import ImageStorage
from app.organizations.dependencies import get_logo_storage
from app.organizations.domain.services.logos import LogoStorage
from app.shared.dependencies import get_db_session


async def get_organization_data(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> OrganizationData:
    return SqlAlchemyOrganizationData(session)


async def get_file_remover(
    documents: Annotated[DocumentStorage, Depends(get_document_storage)],
    media: Annotated[MediaStorage, Depends(get_media_storage)],
    moodboard: Annotated[ImageStorage, Depends(get_moodboard_image_storage)],
    logos: Annotated[LogoStorage, Depends(get_logo_storage)],
) -> FileRemover:
    return StoragesFileRemover(documents, media, moodboard, logos)
