from datetime import date

from app.shared.domain.services.ticketing_catalog import TicketingCatalog
from app.ticketing.application.dto.ticketing_dto import (
    OptionSalesResponse,
    TicketedEventResponse,
    TicketSalesResponse,
    to_option_sales_response,
    to_sales_response,
    to_ticketed_event_response,
)
from app.ticketing.domain.services.occurrence_directory import OccurrenceDirectory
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
    def __init__(self, directory: OccurrenceDirectory, catalog: TicketingCatalog):
        self._directory = directory
        self._catalog = catalog

    async def execute(self, occurrence_id: int, today: date) -> TicketSalesResponse | None:
        occurrence = await self._directory.find_occurrence(occurrence_id)
        if occurrence is None:
            return None
        sales = []
        for slug in occurrence.helloasso_slugs:
            event = await self._catalog.get_event(slug)
            if event is not None:
                sales.append(compute_ticket_sales(event, await self._catalog.list_payments(slug), today))
        return to_sales_response(merge_ticket_sales(sales))


class GetOptionSalesQuery:
    def __init__(self, directory: OccurrenceDirectory, catalog: TicketingCatalog):
        self._directory = directory
        self._catalog = catalog

    async def execute(self, occurrence_id: int) -> list[OptionSalesResponse] | None:
        occurrence = await self._directory.find_occurrence(occurrence_id)
        if occurrence is None:
            return None
        result: list[OptionSalesResponse] = []
        for slug in occurrence.helloasso_slugs:
            event = await self._catalog.get_event(slug)
            if event is not None:
                payments = await self._catalog.list_payments(slug)
                result += [to_option_sales_response(s) for s in count_option_sales(event, payments)]
        return result
