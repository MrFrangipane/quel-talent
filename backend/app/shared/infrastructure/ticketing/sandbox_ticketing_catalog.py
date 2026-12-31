import random
from datetime import date, datetime, time, timedelta

from app.shared.domain.models.ticketing import (
    TicketedEvent,
    TicketHolder,
    TicketOption,
    TicketPayment,
    TicketPaymentState,
)
from app.shared.domain.services.ticketing_catalog import TicketingCatalog
from app.shared.infrastructure.ticketing.attendee_hash import attendee_hash

PAST_SLUG = "bac-a-sable-edition-passee"
NEXT_SLUG = "bac-a-sable-prochaine-edition"
PAST_EVENT_AGE = timedelta(days=120)
NEXT_EVENT_DELAY = timedelta(days=60)

_TICKET_PRICE = 35.0
_OPTIONS = [
    TicketOption(id=1, title="Repas du samedi", price=12.0),
    TicketOption(id=2, title="T-shirt", price=15.0),
    TicketOption(id=3, title="Navette depuis la gare", price=6.0),
]
_FIRST_NAMES = (
    "Alice Bruno Chloé David Emma Félix Gaëlle Hugo Iris Jules Karim Léa Marius Nina Oscar Paula Quentin "
    "Rose Simon Tina Ulysse Violette William Yasmine Zoé Adèle Basile Capucine Dorian Elsa Fanny Gaspard "
    "Hana Isaac Jade Kenza Louis Manon Nathan Olivia"
).split()
_LAST_NAMES = (
    "Martin Durand Petit Leroy Moreau Simon Laurent Michel Garcia Bertrand Roux Vincent Fournier Morel "
    "Girard Andre Mercier Dupont Lambert Bonnet Francois Martinez Legrand Garnier Faure Rousseau "
    "Blanc Guerin Muller"
).split()


def _next_saturday(day: date) -> date:
    """That day when it is one."""
    return day + timedelta(days=(5 - day.weekday()) % 7)


def sandbox_people(count: int, first: int = 0) -> list[tuple[str, str, str]]:
    """First name, last name and email of people who do not exist: example.org receives no email."""
    people = []
    for index in range(first, first + count):
        name = _FIRST_NAMES[index % len(_FIRST_NAMES)]
        surname = _LAST_NAMES[(index * 7) % len(_LAST_NAMES)]
        people.append((name, surname, f"participant{index + 1:02}@example.org"))
    return people


class SandboxTicketingCatalog(TicketingCatalog):
    """Two fictional ticketed events, dated from the day the sandbox was filled, always the same until then:
    one that is over and sold well, one whose sales are under way."""

    def __init__(self, filled_on: date):
        past_day = _next_saturday(filled_on - PAST_EVENT_AGE)
        next_day = _next_saturday(filled_on + NEXT_EVENT_DELAY)
        self._events = {
            PAST_SLUG: self._event(PAST_SLUG, "Édition passée", past_day),
            NEXT_SLUG: self._event(NEXT_SLUG, "Prochaine édition", next_day),
        }
        self._sales = {
            PAST_SLUG: self._sell(1001, 40, 0, past_day - timedelta(days=2), 70),
            NEXT_SLUG: self._sell(2001, 28, 12, filled_on - timedelta(days=1), 35),
        }

    @staticmethod
    def _event(slug: str, title: str, day: date) -> TicketedEvent:
        return TicketedEvent(
            slug=slug,
            title=title,
            url="https://www.helloasso.com/",
            start_date=datetime.combine(day, time(14)),
            end_date=datetime.combine(day + timedelta(days=1), time(16)),
            options=list(_OPTIONS),
        )

    @staticmethod
    def _sell(
        first_order: int, count: int, first_person: int, last_day: date, days: int
    ) -> list[tuple[TicketPayment, TicketHolder]]:
        rng = random.Random(first_order)  # the same sales each time they are read
        people = sandbox_people(count, first_person)
        sold_on = sorted(rng.randrange(days) for _ in people)
        sales = []
        order_id, payer = first_order - 1, ""
        for index, (name, surname, email) in enumerate(people):
            # One order in five holds two tickets: the second has the email of the buyer.
            if index % 6 != 5:
                order_id, payer, day = order_id + 1, email, sold_on[index]
            state = TicketPaymentState.PAID
            if index % 13 == 9:
                state = TicketPaymentState.REFUNDED
            elif index % 13 == 4:
                state = TicketPaymentState.GIFT
            options = [option for option in _OPTIONS if rng.random() < 0.4]
            patron = 10.0 if rng.random() < 0.15 else 0.0
            price = 0.0 if state is TicketPaymentState.GIFT else _TICKET_PRICE
            attendee_id = attendee_hash(name, surname, payer)
            payment = TicketPayment(
                order_id=order_id,
                date=datetime.combine(last_day - timedelta(days=days - 1 - day), time(9 + index % 12, 20)),
                state=state,
                amount=price + patron + sum(option.price for option in options),
                attendee_id=attendee_id,
                patron_amount=patron,
                option_ids=[option.id for option in options],
            )
            holder = TicketHolder(
                id=attendee_id,
                email=payer,
                name=name,
                surname=surname,
                order_id=order_id,
                paid_options=[option.title for option in options],
            )
            sales.append((payment, holder))
        return sales

    async def list_events(self) -> list[TicketedEvent]:
        return list(self._events.values())

    async def list_payments(self, slug: str) -> list[TicketPayment]:
        return sorted((payment for payment, _ in self._sales.get(slug, [])), key=lambda payment: payment.date)

    async def list_ticket_holders(self, slug: str, order_id: int | None = None) -> list[TicketHolder]:
        holders = [
            holder
            for payment, holder in self._sales.get(slug, [])
            if payment.is_valid and order_id in (None, holder.order_id)
        ]
        return sorted(holders, key=lambda holder: holder.name)
