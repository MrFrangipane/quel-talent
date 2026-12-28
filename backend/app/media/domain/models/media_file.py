import re
import secrets
import unicodedata
from dataclasses import dataclass
from datetime import datetime
from pathlib import PurePath

MAX_NAME_LENGTH = 80


@dataclass
class MediaFile:
    """An image or a PDF of an edition, for its emails. Anyone with its address can open it: the `token` makes
    the address impossible to guess. A file never changes: a new version is another file, at another address,
    so the emails already sent keep showing the old one."""

    occurrence_id: int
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


def address_filename(original: str, extension: str) -> str:
    """`Équipe rouge.PNG` → `Equipe-rouge.jpg`, with the extension of what is stored."""
    stem = PurePath(original.replace("\\", "/")).stem
    ascii_stem = unicodedata.normalize("NFKD", stem).encode("ascii", "ignore").decode()
    clean = re.sub(r"[^A-Za-z0-9_]+", "-", ascii_stem)[:MAX_NAME_LENGTH].strip("-")
    return f"{clean or 'fichier'}{extension}"
