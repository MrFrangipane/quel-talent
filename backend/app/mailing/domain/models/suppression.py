from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class SuppressionReason(StrEnum):
    UNSUBSCRIBED = "unsubscribed"  # the person used the link of an email
    ADMIN = "admin"  # added by an admin (asked by phone, bounced address...)


@dataclass(frozen=True)
class MailSuppression:
    """An email that receives no campaign, whatever the edition. Test emails still go (to the admin)."""

    email: str
    reason: SuppressionReason
    created_at: datetime | None = None


def mask_email(email: str) -> str:
    """Shown on the public unsubscribe page: enough to recognise one's address, not to read it."""
    local, _, domain = email.partition("@")
    return f"{local[:1]}***@{domain}" if domain else "***"
