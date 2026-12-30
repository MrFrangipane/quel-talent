import re
import unicodedata
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from enum import StrEnum

from app.shared.domain.errors import BusinessRuleViolation

MAX_SHORT_TEXT = 500
_ADDRESS = re.compile(r"https?://\S+")

# What every sheet has, whatever the edition, and names a template could not read as a field.
_RESERVED_KEYS = {
    "id", "name", "date", "color", "secondary_color", "background_color", "text_color", "banner", "logo",
    "description", "details", "clear", "copy", "fromkeys", "get", "items", "keys", "pop", "popitem",
    "setdefault", "update", "values",
    "and", "or", "not", "in", "is", "if", "else", "true", "false", "none",
}  # fmt: skip


class ContentScope(StrEnum):
    EDITION = "edition"
    TEAM = "team"


class FieldType(StrEnum):
    TEXT = "text"
    LONG_TEXT = "long_text"  # with bold and italic, like a description
    IMAGE = "image"
    LINK = "link"


@dataclass(frozen=True)
class ContentField:
    """A fact an edition chose to fill in for itself or for each of its teams ("Biome"). Templates read it by
    its `key` (`{{ team.biome }}`), which never changes, so the label can."""

    scope: ContentScope
    key: str
    label: str
    type: FieldType


@dataclass
class EditionContent:
    """What the emails say about an edition and how they look. Empty when not filled in. A team has the same
    (`app.ticketing.domain.models.attendee.Team`)."""

    edition_id: int
    name: str = ""  # what emails call it, when that is not `default_name`
    color: str = ""
    secondary_color: str = ""
    background_color: str = ""
    text_color: str = ""
    banner_url: str = ""
    logo_url: str = ""
    description: str = ""
    field_values: dict[str, str] = field(default_factory=dict)  # by field key
    default_name: str = ""  # the edition's own name, read with it and never saved here


def new_field_key(label: str, taken: Iterable[str]) -> str:
    """`Références` gives `references`; a number is added when it is already used."""
    plain = unicodedata.normalize("NFKD", label).encode("ascii", "ignore").decode().lower()
    base = re.sub(r"[^a-z0-9]+", "_", plain).strip("_")[:40].rstrip("_") or "champ"
    if base[0].isdigit():
        base = f"champ_{base}"
    used = {*taken, *_RESERVED_KEYS}
    key, number = base, 2
    while key in used:
        key, number = f"{base}_{number}", number + 1
    return key


def merge_values(
    fields: Iterable[ContentField], current: Mapping[str, str], sent: Mapping[str, str]
) -> dict[str, str]:
    """The values to save: those sent for the edition's fields. The values of removed fields are kept, so that
    a form opened before the removal erases nothing."""
    by_key = {f.key: f for f in fields}
    merged = {key: value for key, value in current.items() if key not in by_key}
    for key, content_field in by_key.items():
        value = sent.get(key, "").strip()
        if not value:
            continue
        if content_field.type in (FieldType.IMAGE, FieldType.LINK) and not _ADDRESS.fullmatch(value):
            raise BusinessRuleViolation(f"{content_field.label} : l'adresse doit commencer par https://")
        if content_field.type is FieldType.TEXT and len(value) > MAX_SHORT_TEXT:
            raise BusinessRuleViolation(f"{content_field.label} : {MAX_SHORT_TEXT} caractères au maximum")
        merged[key] = value
    return merged
