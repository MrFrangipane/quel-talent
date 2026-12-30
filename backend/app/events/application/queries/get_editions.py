from app.events.application.dto.events_dto import EditionResponse, to_edition_response
from app.events.domain.repositories.event_repository import EditionRepository


class GetEditionsQuery:
    def __init__(self, repo: EditionRepository):
        self._repo = repo

    async def execute(self, event_id: int | None, include_deleted: bool) -> list[EditionResponse]:
        editions = await self._repo.get_all_editions(event_id, include_deleted)
        return [to_edition_response(edition) for edition in editions]


class GetEditionQuery:
    def __init__(self, repo: EditionRepository):
        self._repo = repo

    async def execute(self, edition_id: int) -> EditionResponse | None:
        edition = await self._repo.find_edition_by_id(edition_id)
        return to_edition_response(edition) if edition else None
