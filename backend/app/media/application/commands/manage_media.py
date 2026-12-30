from app.media.application.dto.media_dto import MediaFileResponse, to_media_response
from app.media.domain.models.media_file import (
    MediaFile,
    address_filename,
    new_media_key,
    new_media_token,
)
from app.media.domain.repositories.media_repository import MediaRepository
from app.media.domain.services.media_links import MediaLinks
from app.media.domain.services.ports import MediaPreparer, MediaStorage, MediaUsage
from app.shared.domain.errors import BusinessRuleViolation, NotFound, StateConflict
from app.shared.domain.services.unit_of_work import UnitOfWork


class UploadMediaCommand:
    def __init__(
        self,
        repo: MediaRepository,
        preparer: MediaPreparer,
        storage: MediaStorage,
        usage: MediaUsage,
        links: MediaLinks,
        max_size: int,
    ):
        self._repo = repo
        self._preparer = preparer
        self._storage = storage
        self._usage = usage
        self._links = links
        self._max_size = max_size

    async def execute(
        self, edition_id: int, filename: str, content: bytes, author_email: str
    ) -> MediaFileResponse:
        """None when the edition does not exist."""
        if not await self._usage.edition_exists(edition_id):
            raise NotFound("Edition not found")
        if not content:
            raise BusinessRuleViolation("Le fichier est vide")
        if len(content) > self._max_size:
            raise BusinessRuleViolation(
                f"Fichier trop volumineux (maximum {self._max_size // (1024 * 1024)} Mo)"
            )
        prepared = await self._preparer.prepare(content)
        address_name = address_filename(filename, prepared.extension)
        taken = {f.key for f in await self._repo.get_all_files()}
        file = MediaFile(
            edition_id=edition_id,
            key=new_media_key(address_name, taken),
            token=new_media_token(),
            filename=address_name,
            media_type=prepared.media_type,
            size_bytes=len(prepared.content),
            uploaded_by_email=author_email,
            width=prepared.width,
            height=prepared.height,
        )
        await self._storage.store(file.token, prepared.content)
        return to_media_response(await self._repo.add_file(file), self._links)


class DeleteMediaCommand:
    """Refused while a team or a template shows the file. Emails already sent lose it: the page says so."""

    def __init__(
        self, repo: MediaRepository, storage: MediaStorage, usage: MediaUsage, unit_of_work: UnitOfWork
    ):
        self._repo = repo
        self._storage = storage
        self._usage = usage
        self._unit_of_work = unit_of_work

    async def execute(self, file_id: int) -> None:
        file = await self._repo.find_file_by_id(file_id)
        if file is None:
            raise NotFound("File not found")
        users = await self._usage.users_of(file)
        if users:
            raise StateConflict(f"Ce fichier est utilisé par {', '.join(users)}")
        await self._repo.delete_file(file_id)
        await self._unit_of_work.commit()  # a removed file cannot be put back
        await self._storage.delete(file.token)
