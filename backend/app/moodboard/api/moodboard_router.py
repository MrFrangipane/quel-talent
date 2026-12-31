from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile, status

from app.config import settings
from app.identity.dependencies import require_permission
from app.identity.domain.models.permission import Permission
from app.identity.domain.models.user import User
from app.moodboard.application.commands.manage_moodboard import (
    AddMoodboardImageCommand,
    AddMoodboardItemCommand,
    ChangeMoodboardItemCommand,
    DeleteMoodboardItemsCommand,
    MoveMoodboardItemsCommand,
    RestoreMoodboardItemsCommand,
)
from app.moodboard.application.dto.moodboard_dto import (
    MoodboardColorRequest,
    MoodboardFramesRequest,
    MoodboardItemResponse,
    MoodboardItemsRequest,
    MoodboardTextRequest,
    NewMoodboardRectangleRequest,
    NewMoodboardTextRequest,
)
from app.moodboard.application.queries.get_moodboard import GetMoodboardQuery
from app.moodboard.dependencies import (
    get_board_audience,
    get_edition_directory,
    get_moodboard_image_preparer,
    get_moodboard_image_storage,
    get_moodboard_repo,
)
from app.moodboard.domain.models.moodboard_item import Frame
from app.moodboard.domain.repositories.moodboard_repository import MoodboardRepository
from app.moodboard.domain.services.board_audience import BoardAudience
from app.moodboard.domain.services.edition_directory import EditionDirectory
from app.moodboard.domain.services.images import IMAGE_MEDIA_TYPE, ImagePreparer, ImageSize, ImageStorage
from app.shared.dependencies import get_unit_of_work
from app.shared.domain.errors import NotFound
from app.shared.domain.services.unit_of_work import UnitOfWork

moodboard_router = APIRouter()
public_moodboard_router = APIRouter()  # no account: an <img> cannot send the login token

EventsReader = Annotated[User, Depends(require_permission(Permission.READ_EVENTS))]
MoodboardManager = Annotated[User, Depends(require_permission(Permission.MANAGE_MOODBOARD))]
Repo = Annotated[MoodboardRepository, Depends(get_moodboard_repo)]
Editions = Annotated[EditionDirectory, Depends(get_edition_directory)]
Audience = Annotated[BoardAudience, Depends(get_board_audience)]
Storage = Annotated[ImageStorage, Depends(get_moodboard_image_storage)]


@moodboard_router.get(
    "/editions/{edition_id}/moodboard",
    response_model=list[MoodboardItemResponse],
    operation_id="get_moodboard",
)
async def get_moodboard(edition_id: int, _: EventsReader, repo: Repo):
    return await GetMoodboardQuery(repo).execute(edition_id)


@moodboard_router.post(
    "/editions/{edition_id}/moodboard/images",
    response_model=MoodboardItemResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="add_moodboard_image",
)
async def add_moodboard_image(
    edition_id: int,
    file: Annotated[UploadFile, File()],
    x: Annotated[float, Form()],
    y: Annotated[float, Form()],
    width: Annotated[float, Form()],
    height: Annotated[float, Form()],
    _: MoodboardManager,
    repo: Repo,
    editions: Editions,
    preparer: Annotated[ImagePreparer, Depends(get_moodboard_image_preparer)],
    storage: Storage,
    audience: Audience,
):
    content = await file.read(settings.max_upload_size_bytes + 1)
    command = AddMoodboardImageCommand(
        repo, editions, preparer, storage, audience, settings.max_upload_size_bytes
    )
    return await command.execute(edition_id, Frame(x=x, y=y, width=width, height=height), content)


@moodboard_router.post(
    "/editions/{edition_id}/moodboard/rectangles",
    response_model=MoodboardItemResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="add_moodboard_rectangle",
)
async def add_moodboard_rectangle(
    edition_id: int,
    body: NewMoodboardRectangleRequest,
    _: MoodboardManager,
    repo: Repo,
    editions: Editions,
    audience: Audience,
):
    command = AddMoodboardItemCommand(repo, editions, audience)
    return await command.execute(edition_id, body.frame.to_domain(), body.to_domain())


@moodboard_router.post(
    "/editions/{edition_id}/moodboard/texts",
    response_model=MoodboardItemResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="add_moodboard_text",
)
async def add_moodboard_text(
    edition_id: int,
    body: NewMoodboardTextRequest,
    _: MoodboardManager,
    repo: Repo,
    editions: Editions,
    audience: Audience,
):
    command = AddMoodboardItemCommand(repo, editions, audience)
    return await command.execute(edition_id, body.frame.to_domain(), body.to_domain())


@moodboard_router.put(
    "/moodboard-items/{item_id}/color",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="save_moodboard_color",
)
async def save_moodboard_color(
    item_id: int, body: MoodboardColorRequest, _: MoodboardManager, repo: Repo, audience: Audience
):
    await ChangeMoodboardItemCommand(repo, audience).execute(item_id, body.to_domain())


@moodboard_router.put(
    "/moodboard-items/{item_id}/text",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="save_moodboard_text",
)
async def save_moodboard_text(
    item_id: int, body: MoodboardTextRequest, _: MoodboardManager, repo: Repo, audience: Audience
):
    await ChangeMoodboardItemCommand(repo, audience).execute(item_id, body.to_domain())


@moodboard_router.put(
    "/editions/{edition_id}/moodboard/frames",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="move_moodboard_items",
)
async def move_moodboard_items(
    edition_id: int, body: MoodboardFramesRequest, _: MoodboardManager, repo: Repo, audience: Audience
):
    await MoveMoodboardItemsCommand(repo, audience).execute(edition_id, body)


@moodboard_router.post(
    "/editions/{edition_id}/moodboard/mark-deleted",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="mark_moodboard_items_deleted",
)
async def mark_moodboard_items_deleted(
    edition_id: int,
    body: MoodboardItemsRequest,
    _: MoodboardManager,
    repo: Repo,
    storage: Storage,
    audience: Audience,
    unit_of_work: Annotated[UnitOfWork, Depends(get_unit_of_work)],
):
    await DeleteMoodboardItemsCommand(repo, storage, audience, unit_of_work).execute(edition_id, body.ids)


@moodboard_router.post(
    "/editions/{edition_id}/moodboard/restore",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="restore_moodboard_items",
)
async def restore_moodboard_items(
    edition_id: int, body: MoodboardItemsRequest, _: MoodboardManager, repo: Repo, audience: Audience
):
    await RestoreMoodboardItemsCommand(repo, audience).execute(edition_id, body.ids)


@public_moodboard_router.get(
    "/public/moodboard-images/{token}/{size}",
    response_class=Response,
    operation_id="get_moodboard_image",
    include_in_schema=False,  # opened by <img>, not by the API client
)
async def get_moodboard_image(token: str, size: ImageSize, storage: Storage):
    content = await storage.read(token, size)
    if content is None:
        raise NotFound("Image not found")
    return Response(
        content=content,
        media_type=IMAGE_MEDIA_TYPE,
        headers={
            "Cache-Control": "private, max-age=2592000, immutable",
            "X-Content-Type-Options": "nosniff",
            "X-Robots-Tag": "noindex",
        },
    )
