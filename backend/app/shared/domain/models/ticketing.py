from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum


class TicketPaymentState(StrEnum):
    GIFT = "Gift"
    PAID = "Authorized"
    REFUNDED = "Refunded"
    UNKNOWN = "Unknown"


@dataclass(frozen=True)
class TicketOption:
    id: int
    title: str
    price: float


@dataclass(frozen=True)
class TicketedEvent:
    slug: str
    title: str
    url: str
    start_date: datetime
    end_date: datetime
    options: list[TicketOption] = field(default_factory=list)
    banner_url: str | None = None


@dataclass(frozen=True)
class TicketPayment:
    """One ticket (order item) of an order."""

    order_id: int
    date: datetime
    state: TicketPaymentState
    amount: float
    attendee_id: str
    patron_amount: float = 0.0
    option_ids: list[int] = field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        return self.state in (TicketPaymentState.PAID, TicketPaymentState.GIFT)


@dataclass(frozen=True)
class TicketHolder:
    """A person holding a paid (or gifted) ticket. `id` is a stable hash of name + payer email."""

    id: str
    email: str
    name: str
    surname: str
    order_id: int
    paid_options: list[str] = field(default_factory=list)

    @property
    def display_name(self) -> str:
        return f"{self.name} {self.surname}".strip()
