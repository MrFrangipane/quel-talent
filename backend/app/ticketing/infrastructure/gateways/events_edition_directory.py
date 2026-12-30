from app.events.domain.repositories.event_repository import EditionRepository, EventRepository
from app.ticketing.domain.services.edition_directory import EditionDirectory, TicketedEdition


class EventsEditionDirectory(EditionDirectory):
    def __init__(self, event_repo: EventRepository, edition_repo: EditionRepository):
        self._event_repo = event_repo
        self._edition_repo = edition_repo

    async def find_edition(self, edition_id: int) -> TicketedEdition | None:
        edition = await self._edition_repo.find_edition_by_id(edition_id)
        if edition is None:
            return None
        event = await self._event_repo.find_event_by_id(edition.event_id)
        return TicketedEdition(
            id=edition.id,
            event_name=event.name if event else "",
            edition_name=edition.name,
            helloasso_slugs=list(edition.helloasso_slugs),
        )
