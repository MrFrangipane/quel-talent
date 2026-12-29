from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, replace
from datetime import date, datetime
from enum import StrEnum
from typing import Any

from app.content.domain.models.content import ContentField, ContentScope, FieldType
from app.mailing.domain.models.content_sheet import ContentSheet, no_team_variables
from app.mailing.domain.models.mail_style import MailStyle


class VariableGroup(StrEnum):
    RECIPIENT = "recipient"
    TEAM = "team"
    EDITION = "edition"
    LISTS = "lists"


@dataclass(frozen=True)
class MailVariable:
    """A value a template may use, shown in the editor as an insertable chip."""

    name: str  # as written in a template: `first_name`, `team.name`
    type: str  # "texte", "booléen", "liste"
    description: str
    example: str
    group: VariableGroup = VariableGroup.RECIPIENT


_SHEET_VARIABLES = (
    ("name", "texte", "Nom", "Rouge"),
    ("color", "texte", "Couleur (#rrggbb)", "#e11d48"),
    ("secondary_color", "texte", "Couleur secondaire", "#1dd3dc"),
    ("background_color", "texte", "Couleur de fond", "#ffffff"),
    ("text_color", "texte", "Couleur du texte", "#18181b"),
    ("banner", "texte", "Adresse de la bannière", "https://…/banniere.png"),
    ("logo", "texte", "Adresse du logo", "https://…/logo.png"),
    ("description", "texte", "Description mise en forme", "Les as…"),
)


def _sheet_variables(scope: ContentScope) -> list[MailVariable]:
    group = VariableGroup(scope.value)
    return [
        MailVariable(f"{scope.value}.{name}", type_, description, example, group)
        for name, type_, description, example in _SHEET_VARIABLES
    ]


# Those every edition has. `RecipientContext.variables()` provides them, with the edition's own fields.
MAIL_VARIABLES: tuple[MailVariable, ...] = (
    MailVariable("email", "texte", "Adresse email du destinataire", "alice@example.org"),
    MailVariable("first_name", "texte", "Prénom", "Alice"),
    MailVariable("last_name", "texte", "Nom", "Martin"),
    MailVariable("full_name", "texte", "Prénom et nom", "Alice Martin"),
    MailVariable("has_ticket", "booléen", "A déjà un billet", "{% if has_ticket %}…{% endif %}"),
    MailVariable("is_staff", "booléen", "Le participant est staff", "{% if is_staff %}…{% endif %}"),
    MailVariable("order_id", "texte", "Numéro de commande HelloAsso, vide sans billet", "1001"),
    MailVariable("waitlist_position", "nombre", "Place sur la liste d'attente, vide si absent", "3"),
    MailVariable(
        "team", "équipe ou vide", "Équipe, vide si aucune", "{% if team %}…{% endif %}", VariableGroup.TEAM
    ),
    *_sheet_variables(ContentScope.TEAM),
    *_sheet_variables(ContentScope.EDITION),
    MailVariable("edition.date", "texte", "Date (jj/mm/aaaa)", "14/03/2026", VariableGroup.EDITION),
    MailVariable(
        "ticket_url",
        "texte",
        "Page HelloAsso de l'édition, vide si aucune",
        "https://www.helloasso.com/…",
        VariableGroup.EDITION,
    ),
    MailVariable(
        "teams",
        "liste",
        "Toutes les équipes de l'édition, avec les mêmes champs que team",
        "{% for t in teams %}{{ t.name }}<br />{% endfor %}",
        VariableGroup.LISTS,
    ),
    MailVariable(
        "team.details",
        "liste",
        "Les champs remplis de l'équipe, sauf les images",
        "{% for detail in team.details %}{{ detail.label }} : {{ detail.value }}<br />{% endfor %}",
        VariableGroup.LISTS,
    ),
    MailVariable(
        "options",
        "liste",
        "Options payées",
        "{% for option in options %}{{ option }}{% endfor %}",
        VariableGroup.LISTS,
    ),
)

_FIELD_TYPES = {
    FieldType.TEXT: ("texte", "…"),
    FieldType.LONG_TEXT: ("texte", "…"),
    FieldType.IMAGE: ("texte", "https://…/image.png"),
    FieldType.LINK: ("texte", "https://…"),
}


def field_variables(fields: Iterable[ContentField]) -> list[MailVariable]:
    """The variables of the fields an edition added. The same key twice (two editions) counts once."""
    by_name: dict[str, MailVariable] = {}
    for f in fields:
        name = f"{f.scope.value}.{f.key}"
        type_, example = _FIELD_TYPES[f.type]
        by_name.setdefault(name, MailVariable(name, type_, f.label, example, VariableGroup(f.scope.value)))
    return list(by_name.values())


def allowed_variable_names(
    fields: Iterable[ContentField] = (), media_keys: Iterable[str] = ()
) -> frozenset[str]:
    """Every name the renderer accepts, with these fields and these files of the media library. Dotted; the
    fields of a list are its items'."""
    fields = list(fields)
    names = {v.name for v in (*MAIL_VARIABLES, *field_variables(fields))} | {"edition.details"}
    team = {name.removeprefix("team.") for name in names if name.startswith("team.")}
    names |= {f"teams.{name}" for name in team}
    names |= {
        f"{sheet}.details.{name}" for sheet in ("team", "teams", "edition") for name in ("label", "value")
    }
    names |= {f"media.{key}" for key in media_keys}
    # Written by older templates; `edition.…` says the same.
    names |= {"occurrence.name", "occurrence.date", "event.name"}
    return frozenset(names | {name.split(".")[0] for name in names})


@dataclass(frozen=True)
class RecipientTeam(ContentSheet):
    id: int = 0


@dataclass(frozen=True)
class AudienceOccurrence:
    id: int
    name: str
    date: date
    event_name: str
    ticket_url: str = ""  # the HelloAsso page of the first linked HelloAsso event
    teams: tuple[RecipientTeam, ...] = ()
    edition: ContentSheet | None = None  # None: nothing was filled in
    fields: tuple[ContentField, ...] = ()
    media: Mapping[str, str] = field(default_factory=dict)  # addresses of the library's files, by key
    default_style: MailStyle = MailStyle()  # what the edition leaves empty

    @property
    def team_fields(self) -> tuple[ContentField, ...]:
        return tuple(f for f in self.fields if f.scope is ContentScope.TEAM)

    @property
    def style(self) -> MailStyle:
        """The look of its emails."""
        sheet = self.edition
        if sheet is None:
            return self.default_style
        return self.default_style.with_colors(sheet.color, sheet.background_color, sheet.text_color)

    @property
    def edition_sheet(self) -> ContentSheet:
        """With the colors its emails have, chosen or not. Any other empty value is left empty."""
        fields = tuple(f for f in self.fields if f.scope is ContentScope.EDITION)
        sheet = self.edition or ContentSheet(f"{self.event_name} {self.name}".strip())
        style = self.style
        return replace(
            sheet,
            color=style.color,
            background_color=style.background_color,
            text_color=style.text_color,
            fields=fields,
        )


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
    ticket_email: str = ""  # the buyer's: a friend's ticket has the email of whoever bought it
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
        held_on = self.occurrence.date.strftime("%d/%m/%Y")
        return {
            "email": self.email,
            "first_name": self.first_name,
            "last_name": self.last_name,
            "full_name": self.full_name,
            "has_ticket": self.has_ticket,
            "ticket_url": self.occurrence.ticket_url,
            "is_staff": self.is_staff,
            "team": self.team.variables() if self.team else no_team_variables(self.occurrence.team_fields),
            "edition": self.occurrence.edition_sheet.variables() | {"date": held_on},
            "teams": [team.variables() for team in self.occurrence.teams],
            "media": dict(self.occurrence.media),
            "options": list(self.options),
            "order_id": str(self.order_id) if self.order_id is not None else "",
            "waitlist_position": self.waitlist_position if self.waitlist_position is not None else "",
            "occurrence": {"name": self.occurrence.name, "date": held_on},
            "event": {"name": self.occurrence.event_name},
        }


def example_recipient(occurrence: AudienceOccurrence) -> RecipientContext:
    """Stands in for a contact to preview a template before anyone is invited or has a ticket."""
    example_team = RecipientTeam("Rouge", "#e11d48", fields=occurrence.team_fields)
    return RecipientContext(
        contact_key="",
        email="alice@example.org",
        first_name="Alice",
        last_name="Martin",
        occurrence=occurrence,
        attendee_id="",
        is_invited=True,
        has_ticket=True,
        team=occurrence.teams[0] if occurrence.teams else example_team,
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
