from dataclasses import dataclass, field


@dataclass
class AttendeeAssignment:
    """Local data about a ticket holder for one occurrence: staff flag and team. The person itself
    lives in the ticketing platform; `attendee_id` is its stable hash."""

    attendee_id: str
    occurrence_id: int
    is_staff: bool = False
    team_id: int | None = None
    id: int | None = None


@dataclass
class Team:
    """`name` and `color` are used everywhere; the rest is for the emails (empty when unused), the same as an
    edition's `EditionContent`. In `description`, `**…**` is bold and `__…__` italic."""

    occurrence_id: int
    name: str
    color: str
    secondary_color: str = ""
    background_color: str = ""
    text_color: str = ""
    banner_url: str = ""
    logo_url: str = ""
    description: str = ""
    field_values: dict[str, str] = field(default_factory=dict)  # by key of the edition's fields
    id: int | None = None


@dataclass(frozen=True)
class Attendee:
    """Ticket holder merged with its local assignment."""

    id: str
    email: str
    name: str
    surname: str
    paid_options: list[str]
    is_staff: bool
    team_id: int | None
    order_id: int  # ticketing platform order, e.g. to identify oneself on a public questionnaire


@dataclass(frozen=True)
class TicketSales:
    """Cumulative tickets sold per day, with totals."""

    labels: list[str] = field(default_factory=list)
    values: list[int] = field(default_factory=list)
    tickets_sold: int = 0
    total_amount: float = 0.0
    total_patron: float = 0.0
    total_options: float = 0.0


@dataclass(frozen=True)
class OptionSales:
    option_id: int
    title: str
    price: float
    count: int
