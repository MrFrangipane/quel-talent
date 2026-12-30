from datetime import date

from app.shared.domain.errors import NotFound
from app.shared.domain.services.ticketing_catalog import TicketingCatalog
from app.ticketing.application.dto.ticketing_dto import (
    OptionSalesResponse,
    TicketedEventResponse,
    TicketSalesResponse,
    to_option_sales_response,
    to_sales_response,
    to_ticketed_event_response,
)
from app.ticketing.domain.services.edition_directory import EditionDirectory
from app.ticketing.domain.services.sales_statistics import (
    compute_ticket_sales,
    count_option_sales,
    merge_ticket_sales,
)


class GetTicketedEventsQuery:
    def __init__(self, catalog: TicketingCatalog):
        self._catalog = catalog

    async def execute(self) -> list[TicketedEventResponse]:
        return [to_ticketed_event_response(e) for e in await self._catalog.list_events()]


class GetTicketSalesQuery:
    def __init__(self, directory: EditionDirectory, catalog: TicketingCatalog):
        self._directory = directory
        self._catalog = catalog

    async def execute(self, edition_id: int, today: date) -> TicketSalesResponse:
        edition = await self._directory.find_edition(edition_id)
        if edition is None:
            raise NotFound("Edition not found")
        sales = []
        for slug in edition.helloasso_slugs:
            event = await self._catalog.get_event(slug)
            if event is not None:
                sales.append(compute_ticket_sales(event, await self._catalog.list_payments(slug), today))
        return to_sales_response(merge_ticket_sales(sales))


class GetOptionSalesQuery:
    def __init__(self, directory: EditionDirectory, catalog: TicketingCatalog):
        self._directory = directory
        self._catalog = catalog

    async def execute(self, edition_id: int) -> list[OptionSalesResponse]:
        edition = await self._directory.find_edition(edition_id)
        if edition is None:
            raise NotFound("Edition not found")
        result: list[OptionSalesResponse] = []
        for slug in edition.helloasso_slugs:
            event = await self._catalog.get_event(slug)
            if event is not None:
                payments = await self._catalog.list_payments(slug)
                result += [to_option_sales_response(s) for s in count_option_sales(event, payments)]
        return result
