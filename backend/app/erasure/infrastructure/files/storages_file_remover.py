from app.erasure.domain.models.organization_files import OrganizationFiles
from app.erasure.domain.services.ports import FileRemover
from app.finance.domain.services.document_storage import DocumentStorage
from app.media.domain.services.ports import MediaStorage
from app.moodboard.domain.services.images import ImageStorage
from app.organizations.domain.services.logos import LogoStorage


class StoragesFileRemover(FileRemover):
    def __init__(
        self, documents: DocumentStorage, media: MediaStorage, moodboard: ImageStorage, logos: LogoStorage
    ):
        self._documents = documents
        self._media = media
        self._moodboard = moodboard
        self._logos = logos

    async def delete(self, files: OrganizationFiles) -> None:
        for folder in files.proof_folders:
            await self._documents.delete_proof(folder)
        for filename in files.report_filenames:
            await self._documents.delete_report(filename)
        for token in files.media_tokens:
            await self._media.delete(token)
        for token in files.moodboard_tokens:
            await self._moodboard.delete(token)
        for token in files.logo_tokens:
            await self._logos.delete(token)
