import re
import secrets
import unicodedata
from collections.abc import Collection
from dataclasses import dataclass
from datetime import datetime
from pathlib import PurePath

MAX_NAME_LENGTH = 80

# In a template, `media.items` would be the method, not the file.
_RESERVED_KEYS = {name for name in dir(dict) if not name.startswith("_")}


@dataclass
class MediaFile:
    """An image or a PDF of an edition, for its emails. Anyone with its address can open it: the `token` makes
    the address impossible to guess. A file never changes: a new version is another file, at another address,
    so the emails already sent keep showing the old one."""

    occurrence_id: int
    key: str  # what templates call it, whatever the edition: `{{ media.equipe_rouge }}`. Never changes.
    token: str
    filename: str  # part of the address: ASCII letters, digits, `-`, `_` and the extension
    media_type: str
    size_bytes: int
    uploaded_by_email: str
    width: int | None = None  # images only
    height: int | None = None
    uploaded_at: datetime | None = None
    id: int | None = None

    @property
    def is_image(self) -> bool:
        return self.media_type.startswith("image/")


def new_media_token() -> str:
    return secrets.token_urlsafe(16)


def new_media_key(filename: str, taken: Collection[str]) -> str:
    """`Equipe-rouge.jpg` gives `equipe_rouge`; a number is added when it is already used."""
    base = re.sub(r"[^a-z0-9]+", "_", PurePath(filename).stem.lower()).strip("_") or "fichier"
    if base[0].isdigit():
        base = f"fichier_{base}"
    key, number = base, 2
    while key in taken or key in _RESERVED_KEYS:
        key, number = f"{base}_{number}", number + 1
    return key


def address_filename(original: str, extension: str) -> str:
    """`Équipe rouge.PNG` → `Equipe-rouge.jpg`, with the extension of what is stored."""
    stem = PurePath(original.replace("\\", "/")).stem
    ascii_stem = unicodedata.normalize("NFKD", stem).encode("ascii", "ignore").decode()
    clean = re.sub(r"[^A-Za-z0-9_]+", "-", ascii_stem)[:MAX_NAME_LENGTH].strip("-")
    return f"{clean or 'fichier'}{extension}"
