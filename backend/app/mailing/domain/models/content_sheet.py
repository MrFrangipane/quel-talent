from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from app.content.domain.models.content import ContentField, FieldType


class RichText(str):
    """A text where `**…**` is bold, `__…__` italic and line breaks count: the renderer formats it."""


@dataclass(frozen=True)
class MissingValue:
    """Something an email writes that nobody filled in. `source` is the name of the team or of the edition,
    empty when it is the team itself the person does not have."""

    source: str
    label: str


NO_TEAM = MissingValue("", "")


class EmptyField(str):
    """A value left empty. It is false and writes nothing; the renderer notes it when an email writes it."""

    missing: MissingValue

    def __new__(cls, missing: MissingValue):
        value = super().__new__(cls, "")
        value.missing = missing
        return value


class NoTeam(dict):
    """The team of someone who has none: false, with every field of a team, empty. A template can write
    `{{ team.banner or edition.banner }}` without testing the team first."""

    def __bool__(self) -> bool:
        return False


@dataclass(frozen=True)
class ContentSheet:
    """What was filled in for a team or for the edition (« Contenu »), the same for both."""

    name: str
    color: str = ""
    secondary_color: str = ""
    background_color: str = ""
    text_color: str = ""
    banner: str = ""
    logo: str = ""
    description: str = ""
    fields: tuple[ContentField, ...] = ()
    field_values: Mapping[str, str] = field(default_factory=dict)  # by field key

    def variables(self) -> dict[str, Any]:
        """What a template reads as `team.…` or `edition.…`."""
        values: dict[str, Any] = {
            name: getattr(self, name) or EmptyField(MissingValue(self.name, label))
            for name, label in SHEET_LABELS.items()
        }
        if self.description:
            values["description"] = RichText(self.description)
        details = []
        for content_field in self.fields:
            value = self.field_values.get(content_field.key, "")
            if not value:
                values[content_field.key] = EmptyField(MissingValue(self.name, content_field.label))
                continue
            values[content_field.key] = (
                RichText(value) if content_field.type is FieldType.LONG_TEXT else value
            )
            if content_field.type is not FieldType.IMAGE:
                details.append({"label": content_field.label, "value": values[content_field.key]})
        return values | {"details": details}


SHEET_LABELS: Mapping[str, str] = {
    "name": "nom",
    "color": "couleur",
    "secondary_color": "couleur secondaire",
    "background_color": "couleur de fond",
    "text_color": "couleur du texte",
    "banner": "bannière",
    "logo": "logo",
    "description": "description",
}


def no_team_variables(fields: Iterable[ContentField]) -> NoTeam:
    empty = {key: EmptyField(NO_TEAM) for key in (*SHEET_LABELS, *(f.key for f in fields))}
    return NoTeam(empty | {"details": []})
