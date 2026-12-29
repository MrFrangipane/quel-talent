from collections.abc import Mapping

from app.mailing.domain.services.mail_media import MailMedia
from app.media.domain.repositories.media_repository import MediaRepository
from app.media.domain.services.media_links import MediaLinks


class LibraryMailMedia(MailMedia):
    def __init__(self, repo: MediaRepository, links: MediaLinks):
        self._repo = repo
        self._links = links

    async def get_addresses(self) -> Mapping[str, str]:
        return {file.key: self._links.url(file) for file in await self._repo.get_all_files()}
