import hashlib
import logging
import time
from datetime import datetime
from typing import Any

from app.shared.domain.models.ticketing import (
    TicketedEvent,
    TicketHolder,
    TicketOption,
    TicketPayment,
    TicketPaymentState,
)
from app.shared.domain.services.ticketing_catalog import TicketingCatalog
from app.shared.infrastructure.helloasso.helloasso_client import HelloAssoClient

_logger = logging.getLogger(__name__)


def attendee_hash(first_name: str, last_name: str, payer_email: str) -> str:
    """Stable attendee id, identical to the legacy application's so stored rows keep matching."""
    key = f"{first_name.capitalize()} {last_name.capitalize()}-{payer_email.lower()}"
    return hashlib.sha256(key.encode()).hexdigest()


def _parse_datetime(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def event_from_raw(raw: dict) -> TicketedEvent:
    options: dict[int, TicketOption] = {}
    for tier in raw.get("tiers", []):
        for option in tier.get("extraOptions", []):
            if option["price"] == 0:
                continue
            options[option["id"]] = TicketOption(
                id=option["id"], title=option["label"], price=option["price"] / 100
            )
    return TicketedEvent(
        slug=raw["formSlug"],
        title=raw["title"],
        url=raw["url"],
        start_date=_parse_datetime(raw["startDate"]),
        end_date=_parse_datetime(raw["endDate"]),
        options=list(options.values()),
        banner_url=(raw.get("banner") or {}).get("publicUrl"),
    )


def payment_from_raw(order: dict, item_index: int) -> TicketPayment:
    item = order["items"][item_index]

    if "payments" not in order or not order["payments"]:
        state = TicketPaymentState.GIFT
    else:
        raw_state = order["payments"][0]["state"]
        raw_state = {"Canceled": "Refunded", "Refunding": "Refunded"}.get(raw_state, raw_state)
        try:
            state = TicketPaymentState(raw_state)
        except ValueError:
            state = TicketPaymentState.UNKNOWN

    option_ids = [option["optionId"] for option in item.get("options", [])]
    options_amount = sum(option["amount"] for option in item.get("options", []))
    patron_amount = 0.0
    if item.get("priceCategory") == "Pwyw":
        patron_amount = (item["amount"] + options_amount - item.get("minAmount", 0)) / 100

    return TicketPayment(
        order_id=order["id"],
        date=_parse_datetime(order["date"]),
        state=state,
        amount=(item["amount"] + options_amount) / 100,
        attendee_id=attendee_hash(
            item["user"]["firstName"], item["user"]["lastName"], order["payer"]["email"]
        ),
        patron_amount=patron_amount,
        option_ids=option_ids,
    )


def holder_from_raw(order: dict, item_index: int) -> TicketHolder:
    item = order["items"][item_index]
    return TicketHolder(
        id=attendee_hash(item["user"]["firstName"], item["user"]["lastName"], order["payer"]["email"]),
        email=order["payer"]["email"].lower(),
        name=item["user"]["firstName"].capitalize(),
        surname=item["user"]["lastName"].capitalize(),
        order_id=order["id"],
        paid_options=[option["name"] for option in item.get("options", [])],
    )


class _TtlCache:
    def __init__(self, seconds: int):
        self._seconds = seconds
        self._values: dict[str, tuple[float, Any]] = {}

    def get(self, key: str) -> Any | None:
        entry = self._values.get(key)
        if entry is None or time.monotonic() - entry[0] > self._seconds:
            return None
        return entry[1]

    def set(self, key: str, value: Any) -> None:
        self._values[key] = (time.monotonic(), value)


class HelloAssoCatalog(TicketingCatalog):
    """HelloAsso adapter. Raw API responses are cached (default 10 minutes) like the legacy app."""

    def __init__(self, client: HelloAssoClient, cache_seconds: int = 600):
        self._client = client
        self._cache = _TtlCache(cache_seconds)

    async def list_events(self) -> list[TicketedEvent]:
        cached = self._cache.get("events")
        if cached is not None:
            return cached

        _logger.info("Fetching HelloAsso events")
        events: list[TicketedEvent] = []
        for raw in await self._client.get("forms", {"formTypes": "Event"}):
            if raw.get("state") == "Disabled":
                continue
            raw.update(await self._client.get(f"forms/Event/{raw['formSlug']}/public"))
            events.append(event_from_raw(raw))
        self._cache.set("events", events)
        return events

    async def _orders(self, slug: str) -> list[dict]:
        key = f"orders:{slug}"
        cached = self._cache.get(key)
        if cached is not None:
            return cached
        orders = await self._client.get(f"forms/Event/{slug}/orders")
        self._cache.set(key, orders)
        return orders

    async def list_payments(self, slug: str) -> list[TicketPayment]:
        payments = [
            payment_from_raw(order, index)
            for order in await self._orders(slug)
            for index in range(len(order.get("items", [])))
        ]
        return sorted(payments, key=lambda payment: payment.date)

    async def list_ticket_holders(self, slug: str, order_id: int | None = None) -> list[TicketHolder]:
        holders: list[TicketHolder] = []
        for order in await self._orders(slug):
            if order_id is not None and order["id"] != order_id:
                continue
            for index in range(len(order.get("items", []))):
                if payment_from_raw(order, index).is_valid:
                    holders.append(holder_from_raw(order, index))
        return sorted(holders, key=lambda holder: holder.name)
