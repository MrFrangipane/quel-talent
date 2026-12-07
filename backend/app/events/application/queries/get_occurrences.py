from app.events.application.dto.events_dto import OccurrenceResponse, to_occurrence_response
from app.events.domain.repositories.event_repository import OccurrenceRepository


class GetOccurrencesQuery:
    def __init__(self, repo: OccurrenceRepository):
        self._repo = repo

    async def execute(self, event_id: int | None, include_deleted: bool) -> list[OccurrenceResponse]:
        occurrences = await self._repo.get_all_occurrences(event_id, include_deleted)
        return [to_occurrence_response(occurrence) for occurrence in occurrences]


class GetOccurrenceQuery:
    def __init__(self, repo: OccurrenceRepository):
        self._repo = repo

    async def execute(self, occurrence_id: int) -> OccurrenceResponse | None:
        occurrence = await self._repo.find_occurrence_by_id(occurrence_id)
        return to_occurrence_response(occurrence) if occurrence else None
