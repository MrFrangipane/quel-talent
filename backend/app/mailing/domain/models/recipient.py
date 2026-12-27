from dataclasses import dataclass, field
from datetime import date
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
    MailVariable("email", "texte", "Adresse email du participant", "alice@example.org"),
    MailVariable("first_name", "texte", "Prénom", "Alice"),
    MailVariable("last_name", "texte", "Nom", "Martin"),
    MailVariable("full_name", "texte", "Prénom et nom", "Alice Martin"),
    MailVariable("is_staff", "booléen", "Le participant est staff", "{% if is_staff %}…{% endif %}"),
    MailVariable("team", "équipe ou vide", "Équipe, vide si aucune", "{% if team %}…{% endif %}"),
    MailVariable("team.name", "texte", "Nom de l'équipe", "Rouge"),
    MailVariable("team.color", "texte", "Couleur de l'équipe (#rrggbb)", "#e11d48"),
    MailVariable("options", "liste", "Options payées", "{% for option in options %}{{ option }}{% endfor %}"),
    MailVariable("order_id", "texte", "Numéro de commande HelloAsso", "1001"),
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


@dataclass(frozen=True)
class RecipientContext:
    """One attendee of an occurrence, with everything a template may say about them."""

    attendee_id: str
    email: str
    first_name: str
    last_name: str
    is_staff: bool
    team: RecipientTeam | None
    options: tuple[str, ...]
    order_id: int
    occurrence: AudienceOccurrence

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()

    def variables(self) -> dict[str, Any]:
        return {
            "email": self.email,
            "first_name": self.first_name,
            "last_name": self.last_name,
            "full_name": self.full_name,
            "is_staff": self.is_staff,
            "team": {"name": self.team.name, "color": self.team.color} if self.team else None,
            "options": list(self.options),
            "order_id": str(self.order_id),
            "occurrence": {
                "name": self.occurrence.name,
                "date": self.occurrence.date.strftime("%d/%m/%Y"),
            },
            "event": {"name": self.occurrence.event_name},
        }


def example_recipient(occurrence: AudienceOccurrence) -> RecipientContext:
    """Stands in for an attendee to preview a template before anyone has a ticket."""
    return RecipientContext(
        attendee_id="",
        email="alice@example.org",
        first_name="Alice",
        last_name="Martin",
        is_staff=False,
        team=RecipientTeam(0, "Rouge", "#e11d48"),
        options=("Repas du samedi",),
        order_id=1001,
        occurrence=occurrence,
    )


@dataclass(frozen=True)
class Audience:
    """The attendees of an occurrence, sorted by name."""

    occurrence: AudienceOccurrence
    recipients: list[RecipientContext] = field(default_factory=list)

    def find(self, attendee_id: str) -> RecipientContext | None:
        return next((r for r in self.recipients if r.attendee_id == attendee_id), None)
