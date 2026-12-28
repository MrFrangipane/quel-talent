from dataclasses import dataclass

from app.media.application.dto.media_dto import MediaFileResponse, to_media_response
from app.media.domain.repositories.media_repository import MediaRepository
from app.media.domain.services.media_links import MediaLinks
from app.media.domain.services.ports import MediaStorage


class GetMediaFilesQuery:
    def __init__(self, repo: MediaRepository, links: MediaLinks):
        self._repo = repo
        self._links = links

    async def execute(self, occurrence_id: int) -> list[MediaFileResponse]:
        return [to_media_response(f, self._links) for f in await self._repo.get_files(occurrence_id)]


@dataclass(frozen=True)
class MediaContent:
    content: bytes
    media_type: str
    filename: str


class GetPublicMediaQuery:
    """The content behind an address; None unless the whole address is right."""

    def __init__(self, repo: MediaRepository, storage: MediaStorage):
        self._repo = repo
        self._storage = storage

    async def execute(self, token: str, filename: str) -> MediaContent | None:
        file = await self._repo.find_file_by_token(token)
        if file is None or file.filename != filename:
            return None
        content = await self._storage.read(file.token)
        return MediaContent(content, file.media_type, file.filename) if content is not None else None
