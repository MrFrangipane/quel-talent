from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.content.application.commands.manage_content import (
    EditionContents,
    GetEditionContentQuery,
    SaveContentFieldsCommand,
    SaveEditionContentCommand,
)
from app.content.application.dto.content_dto import (
    ContentFieldResponse,
    ContentFieldsRequest,
    EditionContentRequest,
    EditionContentResponse,
    to_field_response,
)
from app.content.dependencies import get_content_repo, get_edition_contents
from app.content.domain.repositories.content_repository import ContentRepository
from app.identity.dependencies import require_permission
from app.identity.domain.models.permission import Permission
from app.identity.domain.models.user import User

content_router = APIRouter()

ContentWriter = Annotated[User, Depends(require_permission(Permission.WRITE_CONTENT))]
Configurator = Annotated[User, Depends(require_permission(Permission.MANAGE_CONFIGURATION))]
Repo = Annotated[ContentRepository, Depends(get_content_repo)]
Contents = Annotated[EditionContents, Depends(get_edition_contents)]


def _found(result):
    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Occurrence not found")
    return result


@content_router.get(
    "/occurrences/{occurrence_id}/content",
    response_model=EditionContentResponse,
    operation_id="get_edition_content",
)
async def get_edition_content(occurrence_id: int, _: ContentWriter, contents: Contents):
    return _found(await GetEditionContentQuery(contents).execute(occurrence_id))


@content_router.put(
    "/occurrences/{occurrence_id}/content",
    response_model=EditionContentResponse,
    operation_id="save_edition_content",
)
async def save_edition_content(
    occurrence_id: int, body: EditionContentRequest, _: ContentWriter, repo: Repo, contents: Contents
):
    return _found(await SaveEditionContentCommand(repo, contents).execute(occurrence_id, body))


@content_router.get(
    "/occurrences/{occurrence_id}/content-fields",
    response_model=list[ContentFieldResponse],
    operation_id="get_content_fields",
)
async def get_content_fields(occurrence_id: int, _: ContentWriter, repo: Repo):
    return [to_field_response(field) for field in await repo.get_fields(occurrence_id)]


@content_router.put(
    "/occurrences/{occurrence_id}/content-fields",
    response_model=list[ContentFieldResponse],
    operation_id="save_content_fields",
)
async def save_content_fields(
    occurrence_id: int, body: ContentFieldsRequest, _: Configurator, repo: Repo, contents: Contents
):
    return _found(await SaveContentFieldsCommand(repo, contents).execute(occurrence_id, body))
