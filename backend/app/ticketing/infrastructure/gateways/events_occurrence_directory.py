from app.events.domain.repositories.event_repository import EventRepository, OccurrenceRepository
from app.ticketing.domain.services.occurrence_directory import OccurrenceDirectory, TicketedOccurrence


class EventsOccurrenceDirectory(OccurrenceDirectory):
    def __init__(self, event_repo: EventRepository, occurrence_repo: OccurrenceRepository):
        self._event_repo = event_repo
        self._occurrence_repo = occurrence_repo

    async def find_occurrence(self, occurrence_id: int) -> TicketedOccurrence | None:
        occurrence = await self._occurrence_repo.find_occurrence_by_id(occurrence_id)
        if occurrence is None:
            return None
        event = await self._event_repo.find_event_by_id(occurrence.event_id)
        return TicketedOccurrence(
            id=occurrence.id,
            event_name=event.name if event else "",
            occurrence_name=occurrence.name,
            helloasso_slugs=list(occurrence.helloasso_slugs),
        )
