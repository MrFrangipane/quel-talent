from app.events.domain.repositories.event_repository import EditionRepository
from app.shared.domain.models.ticketing import TicketHolder
from app.shared.domain.services.ticketing_catalog import TicketingCatalog
from app.surveys.domain.services.survey_audience import SurveyAudience


class TicketingSurveyAudience(SurveyAudience):
    def __init__(self, edition_repo: EditionRepository, catalog: TicketingCatalog):
        self._edition_repo = edition_repo
        self._catalog = catalog

    async def edition_exists(self, edition_id: int) -> bool:
        return await self._edition_repo.find_edition_by_id(edition_id) is not None

    async def list_holders(self, edition_id: int, order_id: int | None = None) -> list[TicketHolder]:
        edition = await self._edition_repo.find_edition_by_id(edition_id)
        if edition is None:
            return []
        holders: dict[str, TicketHolder] = {}
        for slug in edition.helloasso_slugs:
            for holder in await self._catalog.list_ticket_holders(slug, order_id):
                holders.setdefault(holder.id, holder)
        return list(holders.values())
