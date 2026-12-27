from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any


@dataclass(frozen=True)
class MailVariable:
    """A value a template may use, shown in the editor as an insertable chip."""

    name: str  # as written in a template: `first_name`, `team.name`
    type: str  # "texte", "booléen", "liste"
    description: str
    example: str


# The only values a template may use. `RecipientContext.variables()` provides exactly these.
MAIL_VARIABLES: tuple[MailVariable, ...] = (
    MailVariable("email", "texte", "Adresse email du destinataire", "alice@example.org"),
    MailVariable("first_name", "texte", "Prénom", "Alice"),
    MailVariable("last_name", "texte", "Nom", "Martin"),
    MailVariable("full_name", "texte", "Prénom et nom", "Alice Martin"),
    MailVariable("has_ticket", "booléen", "A déjà un billet", "{% if has_ticket %}…{% endif %}"),
    MailVariable("ticket_url", "texte", "Page HelloAsso de l'édition, vide si aucune", "https://www.helloasso.com/…"),
    MailVariable("is_staff", "booléen", "Le participant est staff", "{% if is_staff %}…{% endif %}"),
    MailVariable("team", "équipe ou vide", "Équipe, vide si aucune", "{% if team %}…{% endif %}"),
    MailVariable("team.name", "texte", "Nom de l'équipe", "Rouge"),
    MailVariable("team.color", "texte", "Couleur de l'équipe (#rrggbb)", "#e11d48"),
    MailVariable("options", "liste", "Options payées", "{% for option in options %}{{ option }}{% endfor %}"),
    MailVariable("order_id", "texte", "Numéro de commande HelloAsso, vide sans billet", "1001"),
    MailVariable("waitlist_position", "nombre", "Place sur la liste d'attente, vide si absent", "3"),
    MailVariable("occurrence.name", "texte", "Nom de l'édition", "2026"),
    MailVariable("occurrence.date", "texte", "Date de l'édition (jj/mm/aaaa)", "14/03/2026"),
    MailVariable("event.name", "texte", "Nom de l'évènement", "Festival"),
)  # fmt: skip

# Top-level names, as the renderer checks them (`team` covers `team.name`).
ALLOWED_VARIABLE_NAMES: frozenset[str] = frozenset(v.name.split(".")[0] for v in MAIL_VARIABLES)


@dataclass(frozen=True)
class RecipientTeam:
    id: int
    name: str
    color: str


@dataclass(frozen=True)
class AudienceOccurrence:
    id: int
    name: str
    date: date
    event_name: str
    ticket_url: str = ""  # the HelloAsso page of the first linked HelloAsso event


CONTACT_INVITEE = "invitee"
CONTACT_ATTENDEE = "attendee"


# `RecipientContext.contact_state` of a ticket holder nobody invited (invitees carry ticketing's state).
UNINVITED_STATE = "uninvited"


def invitee_contact_key(invitee_id: int) -> str:
    return f"{CONTACT_INVITEE}:{invitee_id}"


def attendee_contact_key(attendee_id: str) -> str:
    return f"{CONTACT_ATTENDEE}:{attendee_id}"


@dataclass(frozen=True)
class RecipientContext:
    """One contact of an occurrence, with everything a template may say about them. A contact is an
    invitee (with or without a ticket) or a ticket holder nobody invited. `contact_key` identifies them
    across campaigns, before and after they buy: `invitee:<id>` or `attendee:<id>`.

    `attendee_id` is set when the contact is one specific ticket holder; team, staff, options and order
    come from that ticket and stay empty otherwise. `has_ticket` is also true for an invitee who bought
    tickets for a group without being told apart among them.

    Waiting list (invitees only): `invitee_state` is the ticketing state (`ticket`, `waitlisted`…, empty for
    a ticket holder nobody invited); `is_waitlisted` is true when waiting or offered a place (no ticket, not
    declined), `waitlist_position` their place in line. `is_declined`: said they cannot come, so no
    campaign of the edition reaches them."""

    contact_key: str
    email: str
    first_name: str
    last_name: str
    occurrence: AudienceOccurrence
    attendee_id: str | None = None
    invitee_id: int | None = None
    is_invited: bool = False
    has_ticket: bool = False
    group: str = ""
    is_staff: bool = False
    team: RecipientTeam | None = None
    options: tuple[str, ...] = ()
    order_id: int | None = None
    invitee_state: str = ""
    is_waitlisted: bool = False
    waitlist_position: int | None = None
    waitlisted_at: datetime | None = None
    offered_at: datetime | None = None
    declined_at: datetime | None = None

    @property
    def is_declined(self) -> bool:
        return self.declined_at is not None

    @property
    def contact_state(self) -> str:
        """Where they stand: the invitee's state, or `uninvited` for a ticket holder nobody invited."""
        return self.invitee_state or UNINVITED_STATE

    @property
    def is_holder(self) -> bool:
        return self.attendee_id is not None

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()

    def variables(self) -> dict[str, Any]:
        return {
            "email": self.email,
            "first_name": self.first_name,
            "last_name": self.last_name,
            "full_name": self.full_name,
            "has_ticket": self.has_ticket,
            "ticket_url": self.occurrence.ticket_url,
            "is_staff": self.is_staff,
            "team": {"name": self.team.name, "color": self.team.color} if self.team else None,
            "options": list(self.options),
            "order_id": str(self.order_id) if self.order_id is not None else "",
            "waitlist_position": self.waitlist_position if self.waitlist_position is not None else "",
            "occurrence": {
                "name": self.occurrence.name,
                "date": self.occurrence.date.strftime("%d/%m/%Y"),
            },
            "event": {"name": self.occurrence.event_name},
        }


def example_recipient(occurrence: AudienceOccurrence) -> RecipientContext:
    """Stands in for a contact to preview a template before anyone is invited or has a ticket."""
    return RecipientContext(
        contact_key="",
        email="alice@example.org",
        first_name="Alice",
        last_name="Martin",
        occurrence=occurrence,
        attendee_id="",
        is_invited=True,
        has_ticket=True,
        team=RecipientTeam(0, "Rouge", "#e11d48"),
        options=("Repas du samedi",),
        order_id=1001,
    )


@dataclass(frozen=True)
class Audience:
    """The contacts of an occurrence: invitees, then ticket holders nobody invited."""

    occurrence: AudienceOccurrence
    recipients: list[RecipientContext] = field(default_factory=list)

    def find(self, contact_key: str) -> RecipientContext | None:
        return next((r for r in self.recipients if r.contact_key == contact_key), None)
