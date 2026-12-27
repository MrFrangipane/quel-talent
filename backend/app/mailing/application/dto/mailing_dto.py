import datetime

from pydantic import BaseModel, Field

from app.mailing.domain.models.mail_template import MailTemplate
from app.mailing.domain.models.recipient import MailVariable

MAX_BODY_LENGTH = 200_000


# ── Templates ─────────────────────────────────────────────
class MailTemplateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    subject: str = Field(min_length=1, max_length=500)
    body_html: str = Field(max_length=MAX_BODY_LENGTH)


class MailTemplateSummaryResponse(BaseModel):
    id: int
    name: str
    subject: str
    updated_at: datetime.datetime | None
    updated_by_email: str


class MailTemplateResponse(MailTemplateSummaryResponse):
    body_html: str


class MailVariableResponse(BaseModel):
    name: str
    type: str
    description: str
    example: str


# ── Preview ───────────────────────────────────────────────
class MailPreviewRequest(BaseModel):
    subject: str = Field(max_length=500)
    body_html: str = Field(max_length=MAX_BODY_LENGTH)
    occurrence_id: int
    attendee_id: str | None = None  # default: the first attendee


class MailPreviewRecipientResponse(BaseModel):
    attendee_id: str
    full_name: str
    email: str


class MailPreviewResponse(BaseModel):
    """The email as the recipient would get it. When `errors` is not empty the template cannot be rendered
    and the other fields are empty. `recipient` is None when the occurrence has no attendee yet: the preview
    then uses example values."""

    subject: str
    html: str
    text: str
    errors: list[str]
    recipient: MailPreviewRecipientResponse | None


# ── Mapping ───────────────────────────────────────────────
def to_template_summary(template: MailTemplate) -> MailTemplateSummaryResponse:
    return MailTemplateSummaryResponse(
        id=template.id,
        name=template.name,
        subject=template.subject,
        updated_at=template.updated_at,
        updated_by_email=template.updated_by_email,
    )


def to_template_response(template: MailTemplate) -> MailTemplateResponse:
    return MailTemplateResponse(**to_template_summary(template).model_dump(), body_html=template.body_html)


def to_variable_response(variable: MailVariable) -> MailVariableResponse:
    return MailVariableResponse(
        name=variable.name, type=variable.type, description=variable.description, example=variable.example
    )
