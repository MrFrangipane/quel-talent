from typing import Any

from app.erasure.domain.models.organization_files import OrganizationFiles
from app.erasure.domain.services.ports import FileRemover
from app.finance.domain.models.proof import StoredFile
from app.finance.domain.services.document_storage import DocumentStorage
from app.media.domain.services.ports import MediaStorage
from app.moodboard.domain.services.images import ImageStorage
from app.sandbox.domain.services.ports import SandboxFiles


class _Recorded:
    """The storage it is given, which also notes what it stores."""

    def __init__(self, storage: Any, stored: OrganizationFiles):
        self._storage = storage
        self._stored = stored

    def __getattr__(self, name: str) -> Any:
        return getattr(self._storage, name)


class _RecordedDocuments(_Recorded):
    async def store_proof(self, original_filename: str, content: bytes) -> StoredFile:
        file = await self._storage.store_proof(original_filename, content)
        self._stored.proof_folders.add(file.folder)
        return file

    async def store_report(self, filename: str, content: bytes) -> None:
        self._stored.report_filenames.add(filename)
        await self._storage.store_report(filename, content)


class _RecordedMedia(_Recorded):
    async def store(self, token: str, *args: Any) -> None:
        self._stored.media_tokens.add(token)
        await self._storage.store(token, *args)


class _RecordedMoodboard(_Recorded):
    async def store(self, token: str, *args: Any) -> None:
        self._stored.moodboard_tokens.add(token)
        await self._storage.store(token, *args)


class RecordedFiles(SandboxFiles):
    """The storages the sample data goes through, like any upload: what they stored can then be taken back."""

    def __init__(
        self,
        documents: DocumentStorage,
        media: MediaStorage,
        moodboard: ImageStorage,
        remover: FileRemover,
    ):
        self._remover = remover
        self._stored = OrganizationFiles()
        self.documents: Any = _RecordedDocuments(documents, self._stored)
        self.media: Any = _RecordedMedia(media, self._stored)
        self.moodboard: Any = _RecordedMoodboard(moodboard, self._stored)

    @property
    def stored(self) -> OrganizationFiles:
        return self._stored

    async def delete(self, files: OrganizationFiles) -> None:
        await self._remover.delete(files)
