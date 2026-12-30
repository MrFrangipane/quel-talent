from app.events.application.dto.events_dto import EventRequest, EventResponse, to_event_response
from app.events.domain.models.event import Event
from app.events.domain.repositories.event_repository import EventRepository
from app.shared.domain.errors import AlreadyExists, NotFound


class CreateEventCommand:
    def __init__(self, repo: EventRepository):
        self._repo = repo

    async def execute(self, body: EventRequest) -> EventResponse:
        if await self._repo.find_event_by_name(body.name.strip()):
            raise AlreadyExists("Un évènement porte déjà ce nom")
        saved = await self._repo.save_event(Event(name=body.name.strip(), emoji=body.emoji))
        return to_event_response(saved)


class UpdateEventCommand:
    def __init__(self, repo: EventRepository):
        self._repo = repo

    async def execute(self, event_id: int, body: EventRequest) -> EventResponse:
        event = await self._repo.find_event_by_id(event_id)
        if event is None:
            raise NotFound("Event not found")
        homonym = await self._repo.find_event_by_name(body.name.strip())
        if homonym and homonym.id != event_id:
            raise AlreadyExists("Un évènement porte déjà ce nom")
        event.name = body.name.strip()
        event.emoji = body.emoji
        return to_event_response(await self._repo.save_event(event))
