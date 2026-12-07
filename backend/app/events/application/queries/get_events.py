from app.events.application.dto.events_dto import EventResponse, to_event_response
from app.events.domain.repositories.event_repository import EventRepository


class GetEventsQuery:
    def __init__(self, repo: EventRepository):
        self._repo = repo

    async def execute(self) -> list[EventResponse]:
        return [to_event_response(event) for event in await self._repo.get_all_events()]
