from app.events.application.dto.events_dto import (
    CreateOccurrenceRequest,
    OccurrenceResponse,
    UpdateOccurrenceRequest,
    to_occurrence_response,
)
from app.events.domain.models.event import Occurrence
from app.events.domain.repositories.event_repository import EventRepository, OccurrenceRepository
from app.shared.domain.errors import AlreadyExists


class CreateOccurrenceCommand:
    def __init__(self, event_repo: EventRepository, repo: OccurrenceRepository):
        self._event_repo = event_repo
        self._repo = repo

    async def execute(self, event_id: int, body: CreateOccurrenceRequest) -> OccurrenceResponse | None:
        if await self._event_repo.find_event_by_id(event_id) is None:
            return None
        if await self._repo.find_occurrence_by_name(event_id, body.name.strip()):
            raise AlreadyExists("Cette occurrence existe déjà pour cet évènement")
        saved = await self._repo.save_occurrence(
            Occurrence(event_id=event_id, name=body.name.strip(), date=body.date)
        )
        return to_occurrence_response(saved)


class UpdateOccurrenceCommand:
    def __init__(self, repo: OccurrenceRepository):
        self._repo = repo

    async def execute(self, occurrence_id: int, body: UpdateOccurrenceRequest) -> OccurrenceResponse | None:
        occurrence = await self._repo.find_occurrence_by_id(occurrence_id)
        if occurrence is None:
            return None
        homonym = await self._repo.find_occurrence_by_name(occurrence.event_id, body.name.strip())
        if homonym and homonym.id != occurrence_id:
            raise AlreadyExists("Cette occurrence existe déjà pour cet évènement")
        occurrence.name = body.name.strip()
        occurrence.date = body.date
        occurrence.helloasso_slugs = list(dict.fromkeys(body.helloasso_slugs))
        occurrence.attendance_limit = body.attendance_limit
        occurrence.ticket_price = body.ticket_price
        occurrence.budget_security_margin_percent = body.budget_security_margin_percent
        return to_occurrence_response(await self._repo.save_occurrence(occurrence))


class SetOccurrenceHelloAssoSlugsCommand:
    def __init__(self, repo: OccurrenceRepository):
        self._repo = repo

    async def execute(self, occurrence_id: int, slugs: list[str]) -> OccurrenceResponse | None:
        occurrence = await self._repo.find_occurrence_by_id(occurrence_id)
        if occurrence is None:
            return None
        occurrence.helloasso_slugs = list(dict.fromkeys(slugs))
        return to_occurrence_response(await self._repo.save_occurrence(occurrence))


class SetOccurrenceDeletedCommand:
    """Soft delete (`deleted=True`) or restore (`deleted=False`) an occurrence."""

    def __init__(self, repo: OccurrenceRepository):
        self._repo = repo

    async def execute(self, occurrence_id: int, deleted: bool) -> OccurrenceResponse | None:
        occurrence = await self._repo.find_occurrence_by_id(occurrence_id)
        if occurrence is None:
            return None
        occurrence.is_deleted = deleted
        return to_occurrence_response(await self._repo.save_occurrence(occurrence))
