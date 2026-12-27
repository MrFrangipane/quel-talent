import datetime
from dataclasses import dataclass


def normalize_email(email: str) -> str:
    """How every email is stored and compared: trimmed and lowercased. Gmail dots and `+tags` are kept:
    they may be what the person typed on HelloAsso."""
    return email.strip().lower()


@dataclass
class Invitee:
    """Someone the association invites to an occurrence, before (and whether or not) they buy a ticket.

    `linked_attendee_id` is set by an admin when the person bought under another email or name; otherwise
    tickets are matched by email (see `invitee_matching`)."""

    occurrence_id: int
    email: str
    first_name: str = ""
    last_name: str = ""
    group: str = ""
    added_by_email: str = ""
    linked_attendee_id: str | None = None
    added_at: datetime.datetime | None = None
    id: int | None = None

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()
