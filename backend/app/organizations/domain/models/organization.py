import re
import secrets
from dataclasses import dataclass, field

SLUG_PATTERN = r"^[a-z0-9]+(-[a-z0-9]+)*$"
MAX_SLUG_LENGTH = 60


def new_join_secret() -> str:
    return secrets.token_urlsafe(24)


def is_valid_slug(slug: str) -> bool:
    return len(slug) <= MAX_SLUG_LENGTH and re.fullmatch(SLUG_PATTERN, slug) is not None


@dataclass
class Organization:
    """An organization that uses the app, with its own data and members."""

    name: str
    slug: str  # in the address of its pages, `/a/<slug>/...`: never changes
    is_active: bool = True  # when not, nobody can open it; nothing is deleted
    join_secret: str = field(default_factory=new_join_secret)  # whoever has it can join, without any role
    # Shown in its pages, emails and PDFs; empty: the app's own.
    color: str = ""  # "#db2777"
    logo_token: str = ""  # in the public address of the logo
    id: int | None = None

    def replace_join_secret(self) -> None:
        """The links already shared no longer work."""
        self.join_secret = new_join_secret()

    def replace_logo(self) -> str:
        """The token of the new logo."""
        self.logo_token = secrets.token_urlsafe(16)
        return self.logo_token
