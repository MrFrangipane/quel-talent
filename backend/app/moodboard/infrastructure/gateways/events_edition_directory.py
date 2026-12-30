from app.events.domain.repositories.event_repository import EditionRepository
from app.moodboard.domain.services.edition_directory import EditionDirectory


class EventsEditionDirectory(EditionDirectory):
    def __init__(self, editions: EditionRepository):
        self._editions = editions

    async def edition_exists(self, edition_id: int) -> bool:
        edition = await self._editions.find_edition_by_id(edition_id)
        return edition is not None and not edition.is_deleted
