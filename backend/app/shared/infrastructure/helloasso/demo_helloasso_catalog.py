from datetime import datetime, timedelta

from app.shared.domain.models.ticketing import (
    TicketedEvent,
    TicketHolder,
    TicketOption,
    TicketPayment,
    TicketPaymentState,
)
from app.shared.domain.services.ticketing_catalog import TicketingCatalog
from app.shared.infrastructure.helloasso.helloasso_catalog import attendee_hash

_PEOPLE = [
    ("Alice", "Martin", "alice@example.org"),
    ("Bruno", "Durand", "bruno@example.org"),
    ("Chloé", "Petit", "chloe@example.org"),
    ("David", "Leroy", "david@example.org"),
    ("Emma", "Moreau", "emma@example.org"),
    ("Félix", "Simon", "felix@example.org"),
]


class DemoHelloAssoCatalog(TicketingCatalog):
    """Development/test adapter: two fake events with deterministic orders (order ids 1001..1006).

    Order 1003 holds two tickets (Chloé and David) to exercise multi-attendee survey lookups.
    """

    def __init__(self) -> None:
        start = datetime(2026, 1, 10)
        self._events = [
            TicketedEvent(
                slug="demo-week-end",
                title="Week-end démo",
                url="https://www.helloasso.com/",
                start_date=start + timedelta(days=60),
                end_date=start + timedelta(days=62),
                options=[
                    TicketOption(id=1, title="Repas du samedi", price=12.0),
                    TicketOption(id=2, title="T-shirt", price=15.0),
                ],
            ),
            TicketedEvent(
                slug="demo-soiree",
                title="Soirée démo",
                url="https://www.helloasso.com/",
                start_date=start + timedelta(days=30),
                end_date=start + timedelta(days=30),
            ),
        ]
        self._orders: list[tuple[int, int, str, str, str, TicketPaymentState, list[int]]] = []
        order_of_person = [1001, 1002, 1003, 1003, 1004, 1005]
        for index, (name, surname, email) in enumerate(_PEOPLE):
            state = TicketPaymentState.REFUNDED if index == 5 else TicketPaymentState.PAID
            payer_email = _PEOPLE[2][2] if order_of_person[index] == 1003 else email
            options = [1] if index % 2 == 0 else [1, 2] if index == 1 else []
            self._orders.append((order_of_person[index], index, name, surname, payer_email, state, options))

    async def list_events(self) -> list[TicketedEvent]:
        return list(self._events)

    async def list_payments(self, slug: str) -> list[TicketPayment]:
        if slug != "demo-week-end":
            return []
        options = {option.id: option for option in self._events[0].options}
        return [
            TicketPayment(
                order_id=order_id,
                date=datetime(2026, 1, 10) + timedelta(days=day * 3),
                state=state,
                amount=20 + sum(options[o].price for o in option_ids),
                attendee_id=attendee_hash(name, surname, email),
                patron_amount=5.0 if day == 0 else 0.0,
                option_ids=option_ids,
            )
            for order_id, day, name, surname, email, state, option_ids in self._orders
        ]

    async def list_ticket_holders(self, slug: str, order_id: int | None = None) -> list[TicketHolder]:
        if slug != "demo-week-end":
            return []
        options = {option.id: option.title for option in self._events[0].options}
        holders = [
            TicketHolder(
                id=attendee_hash(name, surname, email),
                email=email.lower(),
                name=name.capitalize(),
                surname=surname.capitalize(),
                order_id=o_id,
                paid_options=[options[o] for o in option_ids],
            )
            for o_id, _, name, surname, email, state, option_ids in self._orders
            if state in (TicketPaymentState.PAID, TicketPaymentState.GIFT)
            and (order_id is None or order_id == o_id)
        ]
        return sorted(holders, key=lambda holder: holder.name)
