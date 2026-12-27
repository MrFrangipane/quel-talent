import datetime
from dataclasses import asdict

from pydantic import BaseModel, Field

from app.mailing.domain.models.campaign import (
    Campaign,
    CampaignStatus,
    Delivery,
    DeliveryCounts,
    DeliveryStatus,
)
from app.mailing.domain.models.mail_template import MailTemplate
from app.mailing.domain.models.recipient import MailVariable, RecipientContext
from app.mailing.domain.models.recipient_filter import RecipientFilter, StaffFilter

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


# ── Campaigns ─────────────────────────────────────────────
class RecipientFilterDto(BaseModel):
    """Each criterion left empty keeps everyone. Teams: in one of `team_ids`, or without a team when
    `include_no_team`. Options: paid at least one of `option_titles`."""

    occurrence_id: int
    team_ids: list[int] = []
    include_no_team: bool = False
    staff: StaffFilter = StaffFilter.ALL
    option_titles: list[str] = []


class MailRecipientsSummaryRequest(BaseModel):
    recipient_filter: RecipientFilterDto
    template_id: int


class MailRecipientResponse(BaseModel):
    attendee_id: str
    full_name: str
    email: str
    team_name: str | None
    is_staff: bool


class MailRenderingFailureResponse(BaseModel):
    attendee_id: str
    full_name: str
    error: str


class MailRecipientsSummaryResponse(BaseModel):
    """Who would receive the campaign. `rendering_failures` must be empty to send it. `shared_email_count`
    is the number of addresses that would receive several emails (attendees on one order share an
    address)."""

    recipient_count: int
    shared_email_count: int
    recipients: list[MailRecipientResponse]
    rendering_failures: list[MailRenderingFailureResponse]


class SendTestMailRequest(BaseModel):
    template_id: int
    occurrence_id: int
    attendee_id: str | None = None  # whose values to use; default: the first attendee


class SendTestMailResponse(BaseModel):
    sent_to: str
    subject: str


class MailSenderResponse(BaseModel):
    """Which service sends campaign emails, and from which address."""

    name: str
    delivers: bool  # False: emails are only written to the server log
    from_email: str
    from_name: str


class CreateMailCampaignRequest(BaseModel):
    recipient_filter: RecipientFilterDto
    template_id: int
    expected_recipient_count: int = Field(ge=1)  # as shown to the admin in the summary
    client_request_id: str = Field(min_length=8, max_length=64)  # one per opened form, e.g. a UUID


class MailDeliveryCountsResponse(BaseModel):
    queued: int
    sending: int
    sent: int
    failed: int
    cancelled: int
    total: int


class MailCampaignResponse(BaseModel):
    id: int
    occurrence_id: int
    template_id: int | None
    template_name: str
    subject_source: str
    recipient_filter: RecipientFilterDto
    status: CampaignStatus
    created_at: datetime.datetime | None
    created_by_email: str
    counts: MailDeliveryCountsResponse


class MailDeliveryResponse(BaseModel):
    id: int
    attendee_id: str
    full_name: str
    email: str
    status: DeliveryStatus
    error: str | None
    attempts: int
    sent_at: datetime.datetime | None


class MailCampaignDetailResponse(MailCampaignResponse):
    body_source: str
    deliveries: list[MailDeliveryResponse]


class MailDeliveryContentResponse(MailDeliveryResponse):
    subject: str
    html: str
    text: str


# ── Mapping ───────────────────────────────────────────────
def to_recipient_filter(dto: RecipientFilterDto) -> RecipientFilter:
    return RecipientFilter(
        occurrence_id=dto.occurrence_id,
        team_ids=frozenset(dto.team_ids),
        include_no_team=dto.include_no_team,
        staff=dto.staff,
        option_titles=frozenset(dto.option_titles),
    )


def to_recipient_filter_dto(recipient_filter: RecipientFilter) -> RecipientFilterDto:
    return RecipientFilterDto(
        occurrence_id=recipient_filter.occurrence_id,
        team_ids=sorted(recipient_filter.team_ids),
        include_no_team=recipient_filter.include_no_team,
        staff=recipient_filter.staff,
        option_titles=sorted(recipient_filter.option_titles),
    )


def to_campaign_response(campaign: Campaign, counts: DeliveryCounts) -> MailCampaignResponse:
    return MailCampaignResponse(
        id=campaign.id,
        occurrence_id=campaign.occurrence_id,
        template_id=campaign.template_id,
        template_name=campaign.template_name,
        subject_source=campaign.subject_source,
        recipient_filter=to_recipient_filter_dto(campaign.recipient_filter),
        status=campaign.status,
        created_at=campaign.created_at,
        created_by_email=campaign.created_by_email,
        counts=MailDeliveryCountsResponse(**asdict(counts), total=counts.total),
    )


def to_delivery_response(delivery: Delivery) -> MailDeliveryResponse:
    return MailDeliveryResponse(
        id=delivery.id,
        attendee_id=delivery.attendee_id,
        full_name=delivery.full_name,
        email=delivery.email,
        status=delivery.status,
        error=delivery.error,
        attempts=delivery.attempts,
        sent_at=delivery.sent_at,
    )


def to_recipient_response(recipient: RecipientContext) -> MailRecipientResponse:
    return MailRecipientResponse(
        attendee_id=recipient.attendee_id,
        full_name=recipient.full_name,
        email=recipient.email,
        team_name=recipient.team.name if recipient.team else None,
        is_staff=recipient.is_staff,
    )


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
