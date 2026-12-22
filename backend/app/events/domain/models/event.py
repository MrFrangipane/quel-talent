from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from app.shared.domain.money import ZERO


@dataclass
class Event:
    """A recurring project of the association (e.g. a festival), shown with an emoji."""

    name: str
    emoji: str
    id: int | None = None


@dataclass
class Occurrence:
    """One edition of an event: the unit budgets, expenses, attendees and surveys are attached to."""

    event_id: int
    name: str
    date: date
    helloasso_slugs: list[str] = field(default_factory=list)
    attendance_limit: int = 0
    ticket_price: Decimal = ZERO
    budget_security_margin_percent: int = 10
    is_deleted: bool = False
    id: int | None = None
