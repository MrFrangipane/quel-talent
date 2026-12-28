from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status

from app.config import settings
from app.identity.dependencies import require_permission
from app.identity.domain.models.permission import Permission
from app.identity.domain.models.user import User
from app.media.application.commands.manage_media import DeleteMediaCommand, UploadMediaCommand
from app.media.application.dto.media_dto import MediaFileResponse
from app.media.application.queries.get_media import GetMediaFilesQuery, GetPublicMediaQuery
from app.media.dependencies import (
    get_media_links,
    get_media_preparer,
    get_media_repo,
    get_media_storage,
    get_media_usage,
)
from app.media.domain.repositories.media_repository import MediaRepository
from app.media.domain.services.media_links import MediaLinks
from app.media.domain.services.ports import MediaPreparer, MediaStorage, MediaUsage
from app.shared.dependencies import get_unit_of_work
from app.shared.domain.services.unit_of_work import UnitOfWork

media_router = APIRouter()
public_media_router = APIRouter()  # no account: opened from an email

ContentWriter = Annotated[User, Depends(require_permission(Permission.WRITE_CONTENT))]
Repo = Annotated[MediaRepository, Depends(get_media_repo)]
Storage = Annotated[MediaStorage, Depends(get_media_storage)]
Usage = Annotated[MediaUsage, Depends(get_media_usage)]
Links = Annotated[MediaLinks, Depends(get_media_links)]


@media_router.get(
    "/occurrences/{occurrence_id}/media",
    response_model=list[MediaFileResponse],
    operation_id="get_media_files",
)
async def get_media_files(occurrence_id: int, _: ContentWriter, repo: Repo, links: Links):
    return await GetMediaFilesQuery(repo, links).execute(occurrence_id)


@media_router.post(
    "/occurrences/{occurrence_id}/media",
    response_model=MediaFileResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="upload_media_file",
)
async def upload_media_file(
    occurrence_id: int,
    file: Annotated[UploadFile, File()],
    user: ContentWriter,
    repo: Repo,
    preparer: Annotated[MediaPreparer, Depends(get_media_preparer)],
    storage: Storage,
    usage: Usage,
    links: Links,
):
    content = await file.read(settings.max_upload_size_bytes + 1)
    command = UploadMediaCommand(repo, preparer, storage, usage, links, settings.max_upload_size_bytes)
    result = await command.execute(occurrence_id, file.filename or "", content, user.email)
    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Occurrence not found")
    return result


@media_router.delete(
    "/media/{file_id}", status_code=status.HTTP_204_NO_CONTENT, operation_id="delete_media_file"
)
async def delete_media_file(
    file_id: int,
    _: ContentWriter,
    repo: Repo,
    storage: Storage,
    usage: Usage,
    unit_of_work: Annotated[UnitOfWork, Depends(get_unit_of_work)],
):
    if not await DeleteMediaCommand(repo, storage, usage, unit_of_work).execute(file_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found")


@public_media_router.get(
    "/public/media/{token}/{filename}",
    response_class=Response,
    operation_id="get_public_media",
    include_in_schema=False,  # opened by mail apps, not by the frontend
)
async def get_public_media(token: str, filename: str, repo: Repo, storage: Storage):
    media = await GetPublicMediaQuery(repo, storage).execute(token, filename)
    if media is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found")
    return Response(
        content=media.content,
        media_type=media.media_type,
        headers={
            "Cache-Control": "public, max-age=2592000, immutable",
            "Content-Disposition": f'inline; filename="{media.filename}"',
            "X-Content-Type-Options": "nosniff",
            "X-Robots-Tag": "noindex",
        },
    )
