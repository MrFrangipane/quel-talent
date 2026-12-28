from dataclasses import dataclass
from datetime import datetime


@dataclass
class MailTemplate:
    """An email written in the app: a subject and an MJML body, both with `{{ variables }}`. The body is
    placed inside the common layout when sent."""

    name: str
    subject: str
    body_mjml: str
    updated_by_email: str = ""
    updated_at: datetime | None = None
    id: int | None = None
