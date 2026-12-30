import datetime
from dataclasses import asdict
from enum import StrEnum

from pydantic import BaseModel, Field

from app.content.application.dto.content_dto import Color, EditionContentRequest
from app.content.domain.models.content import ContentScope
from app.mailing.domain.models.campaign import (
    Campaign,
    CampaignStatus,
    Delivery,
    DeliveryCounts,
    DeliveryStatus,
    MailSeries,
)
from app.mailing.domain.models.content_sheet import MissingValue
from app.mailing.domain.models.mail_style import MailFont, MailStyle
from app.mailing.domain.models.mail_template import MailTemplate
from app.mailing.domain.models.recipient import MailVariable, RecipientContext, VariableGroup
from app.mailing.domain.models.recipient_filter import AudienceKind, RecipientFilter, StaffFilter
from app.mailing.domain.models.suppression import MailSuppression, SuppressionReason
from app.organizations.application.dto.branding_dto import PublicOrganizationResponse

MAX_BODY_LENGTH = 200_000


# ── Templates ─────────────────────────────────────────────
class MailStyleRequest(BaseModel):
    font: MailFont
    text_size: int = Field(ge=12, le=20)
    color: Color
    background_color: Color
    text_color: Color


class MailStyleResponse(BaseModel):
    font: MailFont
    text_size: int
    color: str
    background_color: str
    text_color: str


def to_style_response(style: MailStyle) -> MailStyleResponse:
    return MailStyleResponse(**asdict(style))


class MailTemplateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    subject: str = Field(min_length=1, max_length=500)
    body_mjml: str = Field(max_length=MAX_BODY_LENGTH)
    preview_scope: ContentScope | None = None  # shows this content while it is filled in; one template each


class MailTemplateSummaryResponse(BaseModel):
    id: int
    name: str
    subject: str
    preview_scope: ContentScope | None
    updated_at: datetime.datetime | None
    updated_by_email: str


class MailTemplateResponse(MailTemplateSummaryResponse):
    body_mjml: str


class MailVariableResponse(BaseModel):
    name: str
    type: str
    description: str
    example: str
    group: VariableGroup


# ── Preview ───────────────────────────────────────────────
class MailPreviewRequest(BaseModel):
    subject: str = Field(max_length=500)
    body_mjml: str = Field(max_length=MAX_BODY_LENGTH)
    edition_id: int
    contact_key: str | None = Field(default=None, max_length=80)  # default: the first contact


class MailContentPreviewRequest(BaseModel):
    """A sheet being filled in, saved or not. `team_id`: the saved team it will replace."""

    edition_id: int
    scope: ContentScope
    team_id: int | None = None
    content: EditionContentRequest


class MailMissingValueResponse(BaseModel):
    """Something the email writes that nobody filled in. `source` is a team or the edition; empty (and `label`
    too) for the people who have no team."""

    source: str
    label: str
    recipient_count: int


class MailPreviewRecipientResponse(BaseModel):
    contact_key: str
    full_name: str
    email: str


class MailPreviewResponse(BaseModel):
    """The email as the recipient would get it. When `errors` is not empty the template cannot be rendered
    and the other fields are empty. `recipient` is None when the edition has no contact yet: the preview
    then uses example values."""

    subject: str
    html: str
    text: str
    errors: list[str]
    recipient: MailPreviewRecipientResponse | None
    missing: list[MailMissingValueResponse]


# ── Campaigns ─────────────────────────────────────────────
class ContactState(StrEnum):
    """Where a contact stands. The first six are an invitee's (see ticketing's `InviteeState`)."""

    TICKET_DECLINED = "ticket_declined"
    TICKET = "ticket"
    DECLINED = "declined"
    OFFERED = "offered"
    WAITLISTED = "waitlisted"
    INVITED = "invited"
    UNINVITED = "uninvited"  # a ticket holder nobody invited


class RecipientFilterDto(BaseModel):
    """`audience` picks ticket holders (default), invitees without a ticket, every invitee or everyone. Each
    other criterion left empty keeps everyone. Groups: invitees of one of `groups`. Teams: in one of
    `team_ids`, or without a team when `include_no_team`. Options: paid at least one of `option_titles`.
    Team, staff and option criteria, when set, keep only ticket holders. `not_received_series` leaves out
    contacts who received (or are about to receive) a campaign of these series. `contact_keys`: only these
    contacts (a selection), empty keeps everyone. `states`: only contacts in one of these states (the invite
    list's status filter), empty keeps everyone."""

    edition_id: int
    audience: AudienceKind = AudienceKind.TICKET_HOLDERS
    groups: list[str] = []
    team_ids: list[int] = []
    include_no_team: bool = False
    staff: StaffFilter = StaffFilter.ALL
    option_titles: list[str] = []
    not_received_series: list[int] = []
    contact_keys: list[str] = Field(default=[], max_length=5000)
    states: list[ContactState] = []


class MailRecipientsSummaryRequest(BaseModel):
    recipient_filter: RecipientFilterDto
    template_id: int


class MailRecipientResponse(BaseModel):
    contact_key: str
    full_name: str
    email: str
    has_ticket: bool
    group: str  # the invitee's group, empty for a ticket holder nobody invited
    team_name: str | None
    is_staff: bool


class MailRenderingFailureResponse(BaseModel):
    contact_key: str
    full_name: str
    error: str


class MailRecipientsSummaryResponse(BaseModel):
    """Who would receive the campaign. `rendering_failures` must be empty to send it; `missing`
    may not. `shared_email_count`
    is the number of addresses that would receive several emails (attendees on one order share an
    address). The excluded counts are contacts the filter selects but who already received one of its
    series, whose email is unsubscribed, or who said they cannot come."""

    recipient_count: int
    shared_email_count: int
    excluded_already_received: int
    excluded_unsubscribed: int
    excluded_declined: int
    recipients: list[MailRecipientResponse]
    rendering_failures: list[MailRenderingFailureResponse]
    missing: list[MailMissingValueResponse]


class SendTestMailRequest(BaseModel):
    template_id: int
    edition_id: int
    contact_key: str | None = Field(default=None, max_length=80)  # whose values to use; default: the first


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


class CreateFollowUpRequest(BaseModel):
    expected_recipient_count: int = Field(ge=1)  # as shown in the follow-up summary
    client_request_id: str = Field(min_length=8, max_length=64)


class MailDeliveryCountsResponse(BaseModel):
    queued: int
    sending: int
    sent: int
    failed: int
    cancelled: int
    total: int


class MailCampaignResponse(BaseModel):
    id: int
    edition_id: int
    template_id: int | None
    template_name: str
    subject_source: str
    recipient_filter: RecipientFilterDto
    status: CampaignStatus
    created_at: datetime.datetime | None
    created_by_email: str
    series_id: int  # the id of the first pass
    pass_number: int  # 1 for the first pass
    counts: MailDeliveryCountsResponse


class MailDeliveryResponse(BaseModel):
    id: int
    contact_key: str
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


class MailSeriesResponse(BaseModel):
    """A campaign and the passes sent later to who had not received it."""

    id: int  # the id of the first pass
    template_name: str
    subject_source: str
    pass_count: int
    first_sent_at: datetime.datetime | None
    last_sent_at: datetime.datetime | None


class MailContactSeriesResponse(BaseModel):
    series_id: int
    status: DeliveryStatus  # the best of the contact's deliveries in the series


class MailContactResponse(BaseModel):
    """An invitee, or a ticket holder nobody invited, with the campaigns they received."""

    contact_key: str
    invitee_id: int | None
    attendee_id: str | None  # the ticket holder they are, when known
    full_name: str
    email: str
    group: str
    is_invited: bool
    has_ticket: bool
    team_id: int | None
    team_name: str | None
    is_staff: bool
    options: list[str]  # paid options of their ticket
    order_id: int | None  # of their ticket: the same for tickets bought together
    ticket_email: str  # the buyer's, empty without a ticket
    unsubscribed: bool
    series: list[MailContactSeriesResponse]  # only series with a delivery to them
    state: ContactState
    waitlist_position: int | None
    waitlisted_at: datetime.datetime | None
    offered_at: datetime.datetime | None
    declined_at: datetime.datetime | None


class MailContactsResponse(BaseModel):
    series: list[MailSeriesResponse]
    contacts: list[MailContactResponse]


# ── Unsubscribe ───────────────────────────────────────────
class UnsubscribeResponse(BaseModel):
    organization: PublicOrganizationResponse
    email_masked: str  # a***@example.org
    unsubscribed: bool  # already, for the page before confirming; true after confirming


class MailSuppressionRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)


class MailSuppressionResponse(BaseModel):
    email: str
    reason: SuppressionReason
    created_at: datetime.datetime | None


# ── Mapping ───────────────────────────────────────────────
def to_missing_response(value: MissingValue, recipient_count: int) -> MailMissingValueResponse:
    return MailMissingValueResponse(source=value.source, label=value.label, recipient_count=recipient_count)


def to_recipient_filter(dto: RecipientFilterDto) -> RecipientFilter:
    return RecipientFilter(
        edition_id=dto.edition_id,
        team_ids=frozenset(dto.team_ids),
        include_no_team=dto.include_no_team,
        staff=dto.staff,
        option_titles=frozenset(dto.option_titles),
        audience=dto.audience,
        groups=frozenset(group.strip() for group in dto.groups if group.strip()),
        not_received_series=frozenset(dto.not_received_series),
        contact_keys=frozenset(dto.contact_keys),
        states=frozenset(state.value for state in dto.states),
    )


def to_recipient_filter_dto(recipient_filter: RecipientFilter) -> RecipientFilterDto:
    return RecipientFilterDto(
        edition_id=recipient_filter.edition_id,
        team_ids=sorted(recipient_filter.team_ids),
        include_no_team=recipient_filter.include_no_team,
        staff=recipient_filter.staff,
        option_titles=sorted(recipient_filter.option_titles),
        audience=recipient_filter.audience,
        groups=sorted(recipient_filter.groups),
        not_received_series=sorted(recipient_filter.not_received_series),
        contact_keys=sorted(recipient_filter.contact_keys),
        states=[ContactState(state) for state in sorted(recipient_filter.states)],
    )


def to_campaign_response(
    campaign: Campaign, counts: DeliveryCounts, pass_number: int
) -> MailCampaignResponse:
    return MailCampaignResponse(
        id=campaign.id,
        edition_id=campaign.edition_id,
        template_id=campaign.template_id,
        template_name=campaign.template_name,
        subject_source=campaign.subject_source,
        recipient_filter=to_recipient_filter_dto(campaign.recipient_filter),
        status=campaign.status,
        created_at=campaign.created_at,
        created_by_email=campaign.created_by_email,
        series_id=campaign.series_id or campaign.id,
        pass_number=pass_number,
        counts=MailDeliveryCountsResponse(**asdict(counts), total=counts.total),
    )


def to_delivery_response(delivery: Delivery) -> MailDeliveryResponse:
    return MailDeliveryResponse(
        id=delivery.id,
        contact_key=delivery.contact_key,
        full_name=delivery.full_name,
        email=delivery.email,
        status=delivery.status,
        error=delivery.error,
        attempts=delivery.attempts,
        sent_at=delivery.sent_at,
    )


def to_recipient_response(recipient: RecipientContext) -> MailRecipientResponse:
    return MailRecipientResponse(
        contact_key=recipient.contact_key,
        full_name=recipient.full_name,
        email=recipient.email,
        has_ticket=recipient.has_ticket,
        group=recipient.group,
        team_name=recipient.team.name if recipient.team else None,
        is_staff=recipient.is_staff,
    )


def to_template_summary(template: MailTemplate) -> MailTemplateSummaryResponse:
    return MailTemplateSummaryResponse(
        id=template.id,
        name=template.name,
        subject=template.subject,
        preview_scope=template.preview_scope,
        updated_at=template.updated_at,
        updated_by_email=template.updated_by_email,
    )


def to_template_response(template: MailTemplate) -> MailTemplateResponse:
    return MailTemplateResponse(
        **to_template_summary(template).model_dump(),
        body_mjml=template.body_mjml,
    )


def to_variable_response(variable: MailVariable) -> MailVariableResponse:
    return MailVariableResponse(
        name=variable.name,
        type=variable.type,
        description=variable.description,
        example=variable.example,
        group=variable.group,
    )


def to_series_response(series: MailSeries) -> MailSeriesResponse:
    return MailSeriesResponse(
        id=series.id,
        template_name=series.template_name,
        subject_source=series.subject_source,
        pass_count=series.pass_count,
        first_sent_at=series.first_sent_at,
        last_sent_at=series.last_sent_at,
    )


def to_suppression_response(suppression: MailSuppression) -> MailSuppressionResponse:
    return MailSuppressionResponse(
        email=suppression.email, reason=suppression.reason, created_at=suppression.created_at
    )
