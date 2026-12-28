from dataclasses import dataclass
from datetime import datetime

from app.content.domain.models.content import ContentScope


@dataclass
class MailTemplate:
    """An email written in the app: a subject and the whole email in MJML, both with `{{ variables }}`. Only
    the unsubscribe footer is added when it is sent. `preview_scope`: the one template that shows a team's or
    the edition's content while it is being filled in."""

    name: str
    subject: str
    body_mjml: str
    preview_scope: ContentScope | None = None
    updated_by_email: str = ""
    updated_at: datetime | None = None
    id: int | None = None
