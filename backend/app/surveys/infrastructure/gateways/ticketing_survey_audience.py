from app.events.domain.repositories.event_repository import OccurrenceRepository
from app.shared.domain.models.ticketing import TicketHolder
from app.shared.domain.services.ticketing_catalog import TicketingCatalog
from app.surveys.domain.services.survey_audience import SurveyAudience


class TicketingSurveyAudience(SurveyAudience):
    def __init__(self, occurrence_repo: OccurrenceRepository, catalog: TicketingCatalog):
        self._occurrence_repo = occurrence_repo
        self._catalog = catalog

    async def occurrence_exists(self, occurrence_id: int) -> bool:
        return await self._occurrence_repo.find_occurrence_by_id(occurrence_id) is not None

    async def list_holders(self, occurrence_id: int, order_id: int | None = None) -> list[TicketHolder]:
        occurrence = await self._occurrence_repo.find_occurrence_by_id(occurrence_id)
        if occurrence is None:
            return []
        holders: dict[str, TicketHolder] = {}
        for slug in occurrence.helloasso_slugs:
            for holder in await self._catalog.list_ticket_holders(slug, order_id):
                holders.setdefault(holder.id, holder)
        return list(holders.values())
