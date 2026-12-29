from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.content.dependencies import get_content_repo
from app.content.domain.repositories.content_repository import ContentRepository
from app.identity.dependencies import require_permission
from app.identity.domain.models.permission import Permission
from app.identity.domain.models.user import User
from app.mailing.application.campaign_planning import CampaignPlanner
from app.mailing.application.commands.manage_campaign import (
    CancelMailCampaignCommand,
    CreateFollowUpCampaignCommand,
    CreateMailCampaignCommand,
    RetryMailCampaignCommand,
)
from app.mailing.application.commands.manage_suppressions import (
    AddMailSuppressionCommand,
    GetMailSuppressionsQuery,
    GetUnsubscribeQuery,
    RemoveMailSuppressionCommand,
    UnsubscribeCommand,
)
from app.mailing.application.commands.save_style import GetMailStyleQuery, SaveMailStyleCommand
from app.mailing.application.commands.save_template import (
    CreateMailTemplateCommand,
    DeleteMailTemplateCommand,
    UpdateMailTemplateCommand,
)
from app.mailing.application.commands.send_test_mail import SendTestMailCommand
from app.mailing.application.dto.mailing_dto import (
    CreateFollowUpRequest,
    CreateMailCampaignRequest,
    MailCampaignDetailResponse,
    MailCampaignResponse,
    MailContactsResponse,
    MailContentPreviewRequest,
    MailDeliveryContentResponse,
    MailPreviewRequest,
    MailPreviewResponse,
    MailRecipientsSummaryRequest,
    MailRecipientsSummaryResponse,
    MailSenderResponse,
    MailSeriesResponse,
    MailStyleRequest,
    MailStyleResponse,
    MailSuppressionRequest,
    MailSuppressionResponse,
    MailTemplateRequest,
    MailTemplateResponse,
    MailTemplateSummaryResponse,
    MailVariableResponse,
    SendTestMailRequest,
    SendTestMailResponse,
    UnsubscribeResponse,
)
from app.mailing.application.queries.get_campaigns import (
    GetMailCampaignQuery,
    GetMailCampaignsQuery,
    GetMailDeliveryQuery,
)
from app.mailing.application.queries.get_contacts import GetMailContactsQuery, GetMailSeriesQuery
from app.mailing.application.queries.get_recipients_summary import (
    GetFollowUpSummaryQuery,
    GetMailRecipientsSummaryQuery,
)
from app.mailing.application.queries.get_templates import (
    GetMailTemplateQuery,
    GetMailTemplatesQuery,
    GetMailVariablesQuery,
)
from app.mailing.application.queries.preview_template import PreviewContentQuery, PreviewMailTemplateQuery
from app.mailing.dependencies import (
    get_campaign_planner,
    get_content_preview_template,
    get_mail_audience,
    get_mail_campaign_repo,
    get_mail_identity,
    get_mail_media,
    get_mail_renderer,
    get_mail_sender,
    get_mail_style_repo,
    get_mail_suppression_repo,
    get_mail_template_repo,
    get_unsubscribe_links,
)
from app.mailing.domain.repositories.campaign_repository import MailCampaignRepository
from app.mailing.domain.repositories.style_repository import MailStyleRepository
from app.mailing.domain.repositories.suppression_repository import MailSuppressionRepository
from app.mailing.domain.repositories.template_repository import MailTemplateRepository
from app.mailing.domain.services.mail_audience import MailAudience
from app.mailing.domain.services.mail_media import MailMedia
from app.mailing.domain.services.mail_renderer import MailRenderer
from app.mailing.domain.services.mail_sender import MailIdentity, MailSender
from app.shared.dependencies import get_client_key, get_rate_limiter
from app.shared.domain.services.rate_limiter import RateLimiter

templates_router = APIRouter()
campaigns_router = APIRouter()
public_unsubscribe_router = APIRouter()  # no account: the link of an email

MailingManager = Annotated[User, Depends(require_permission(Permission.MANAGE_MAILING))]
ContentWriter = Annotated[User, Depends(require_permission(Permission.WRITE_CONTENT))]
TemplateRepo = Annotated[MailTemplateRepository, Depends(get_mail_template_repo)]
CampaignRepo = Annotated[MailCampaignRepository, Depends(get_mail_campaign_repo)]
Renderer = Annotated[MailRenderer, Depends(get_mail_renderer)]
Audience = Annotated[MailAudience, Depends(get_mail_audience)]
Planner = Annotated[CampaignPlanner, Depends(get_campaign_planner)]
SuppressionRepo = Annotated[MailSuppressionRepository, Depends(get_mail_suppression_repo)]
Contents = Annotated[ContentRepository, Depends(get_content_repo)]
Media = Annotated[MailMedia, Depends(get_mail_media)]
Styles = Annotated[MailStyleRepository, Depends(get_mail_style_repo)]
Sender = Annotated[MailSender, Depends(get_mail_sender)]
Identity = Annotated[MailIdentity, Depends(get_mail_identity)]

_TEMPLATE_NOT_FOUND = HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Template not found")
_OCCURRENCE_NOT_FOUND = HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Occurrence not found")


def _found(result, error: HTTPException = _TEMPLATE_NOT_FOUND):
    if result is None:
        raise error
    return result


# ── Templates ─────────────────────────────────────────────
@templates_router.get(
    "/mail-templates", response_model=list[MailTemplateSummaryResponse], operation_id="get_mail_templates"
)
async def get_mail_templates(_: MailingManager, repo: TemplateRepo):
    return await GetMailTemplatesQuery(repo).execute()


@templates_router.get(
    "/mail-templates/{template_id}", response_model=MailTemplateResponse, operation_id="get_mail_template"
)
async def get_mail_template(template_id: int, _: MailingManager, repo: TemplateRepo):
    return _found(await GetMailTemplateQuery(repo).execute(template_id))


@templates_router.post(
    "/mail-templates",
    response_model=MailTemplateResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="create_mail_template",
)
async def create_mail_template(
    body: MailTemplateRequest,
    user: MailingManager,
    repo: TemplateRepo,
    renderer: Renderer,
    contents: Contents,
    media: Media,
):
    return await CreateMailTemplateCommand(repo, renderer, contents, media).execute(body, user.email)


@templates_router.put(
    "/mail-templates/{template_id}", response_model=MailTemplateResponse, operation_id="update_mail_template"
)
async def update_mail_template(
    template_id: int,
    body: MailTemplateRequest,
    user: MailingManager,
    repo: TemplateRepo,
    renderer: Renderer,
    contents: Contents,
    media: Media,
):
    command = UpdateMailTemplateCommand(repo, renderer, contents, media)
    return _found(await command.execute(template_id, body, user.email))


@templates_router.delete(
    "/mail-templates/{template_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="delete_mail_template",
)
async def delete_mail_template(template_id: int, _: MailingManager, repo: TemplateRepo):
    if not await DeleteMailTemplateCommand(repo).execute(template_id):
        raise _TEMPLATE_NOT_FOUND


@templates_router.post(
    "/mail-templates/preview", response_model=MailPreviewResponse, operation_id="preview_mail_template"
)
async def preview_mail_template(
    body: MailPreviewRequest, _: MailingManager, audience: Audience, renderer: Renderer
):
    return _found(
        await PreviewMailTemplateQuery(audience, renderer, get_unsubscribe_links()).execute(body),
        _OCCURRENCE_NOT_FOUND,
    )


@templates_router.post(
    "/mail-templates/preview-content", response_model=MailPreviewResponse, operation_id="preview_mail_content"
)
async def preview_mail_content(
    body: MailContentPreviewRequest,
    _: ContentWriter,
    audience: Audience,
    templates: TemplateRepo,
    renderer: Renderer,
):
    query = PreviewContentQuery(
        audience, templates, renderer, get_unsubscribe_links(), get_content_preview_template()
    )
    return _found(await query.execute(body), _OCCURRENCE_NOT_FOUND)


@templates_router.get(
    "/mail-variables", response_model=list[MailVariableResponse], operation_id="get_mail_variables"
)
async def get_mail_variables(_: MailingManager, contents: Contents, occurrence_id: int | None = None):
    """With the fields of an occurrence, or of all of them."""
    return await GetMailVariablesQuery(contents).execute(occurrence_id)


@templates_router.get("/mail-style", response_model=MailStyleResponse, operation_id="get_mail_style")
async def get_mail_style(_: MailingManager, styles: Styles):
    return await GetMailStyleQuery(styles).execute()


@templates_router.put("/mail-style", response_model=MailStyleResponse, operation_id="save_mail_style")
async def save_mail_style(body: MailStyleRequest, _: MailingManager, styles: Styles):
    """The look of every email, where neither its template nor its edition says otherwise."""
    return await SaveMailStyleCommand(styles).execute(body)


# ── Campaigns ─────────────────────────────────────────────
_CAMPAIGN_NOT_FOUND = HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Campaign not found")
_CAMPAIGN_OR_OCCURRENCE_NOT_FOUND = HTTPException(
    status_code=status.HTTP_404_NOT_FOUND, detail="Campaign or occurrence not found"
)
_TEMPLATE_OR_OCCURRENCE_NOT_FOUND = HTTPException(
    status_code=status.HTTP_404_NOT_FOUND, detail="Template or occurrence not found"
)


@campaigns_router.post(
    "/mail-campaigns/recipients-summary",
    response_model=MailRecipientsSummaryResponse,
    operation_id="get_mail_recipients_summary",
)
async def get_mail_recipients_summary(
    body: MailRecipientsSummaryRequest,
    _: MailingManager,
    planner: Planner,
):
    return _found(
        await GetMailRecipientsSummaryQuery(planner).execute(body),
        _TEMPLATE_OR_OCCURRENCE_NOT_FOUND,
    )


@campaigns_router.get("/mail-sender", response_model=MailSenderResponse, operation_id="get_mail_sender")
async def get_mail_sender_info(_: MailingManager, sender: Sender, identity: Identity):
    return MailSenderResponse(
        name=sender.name, delivers=sender.delivers, from_email=identity.email, from_name=identity.name
    )


@campaigns_router.post(
    "/mail-campaigns/test", response_model=SendTestMailResponse, operation_id="send_test_mail"
)
async def send_test_mail(
    body: SendTestMailRequest,
    user: MailingManager,
    audience: Audience,
    templates: TemplateRepo,
    renderer: Renderer,
    sender: Sender,
    identity: Identity,
):
    command = SendTestMailCommand(audience, templates, renderer, sender, identity, get_unsubscribe_links())
    return _found(await command.execute(body, user.email), _TEMPLATE_OR_OCCURRENCE_NOT_FOUND)


@campaigns_router.post(
    "/mail-campaigns",
    response_model=MailCampaignResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="create_mail_campaign",
)
async def create_mail_campaign(
    body: CreateMailCampaignRequest,
    user: MailingManager,
    repo: CampaignRepo,
    planner: Planner,
):
    command = CreateMailCampaignCommand(repo, planner)
    return _found(await command.execute(body, user.email), _TEMPLATE_OR_OCCURRENCE_NOT_FOUND)


@campaigns_router.get(
    "/mail-campaigns", response_model=list[MailCampaignResponse], operation_id="get_mail_campaigns"
)
async def get_mail_campaigns(_: MailingManager, repo: CampaignRepo):
    return await GetMailCampaignsQuery(repo).execute()


@campaigns_router.get(
    "/mail-campaigns/{campaign_id}",
    response_model=MailCampaignDetailResponse,
    operation_id="get_mail_campaign",
)
async def get_mail_campaign(campaign_id: int, _: MailingManager, repo: CampaignRepo):
    return _found(await GetMailCampaignQuery(repo).execute(campaign_id), _CAMPAIGN_NOT_FOUND)


@campaigns_router.get(
    "/mail-campaigns/{campaign_id}/deliveries/{delivery_id}",
    response_model=MailDeliveryContentResponse,
    operation_id="get_mail_delivery",
)
async def get_mail_delivery(campaign_id: int, delivery_id: int, _: MailingManager, repo: CampaignRepo):
    return _found(
        await GetMailDeliveryQuery(repo).execute(campaign_id, delivery_id),
        HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Delivery not found"),
    )


@campaigns_router.post(
    "/mail-campaigns/{campaign_id}/retry",
    response_model=MailCampaignResponse,
    operation_id="retry_mail_campaign",
)
async def retry_mail_campaign(campaign_id: int, _: MailingManager, repo: CampaignRepo):
    return _found(await RetryMailCampaignCommand(repo).execute(campaign_id), _CAMPAIGN_NOT_FOUND)


@campaigns_router.post(
    "/mail-campaigns/{campaign_id}/cancel",
    response_model=MailCampaignResponse,
    operation_id="cancel_mail_campaign",
)
async def cancel_mail_campaign(campaign_id: int, _: MailingManager, repo: CampaignRepo):
    return _found(await CancelMailCampaignCommand(repo).execute(campaign_id), _CAMPAIGN_NOT_FOUND)


# ── Passes and contacts ───────────────────────────────────
@campaigns_router.post(
    "/mail-campaigns/{campaign_id}/follow-up/summary",
    response_model=MailRecipientsSummaryResponse,
    operation_id="get_mail_follow_up_summary",
)
async def get_mail_follow_up_summary(
    campaign_id: int, _: MailingManager, repo: CampaignRepo, planner: Planner
):
    """Who a new pass of the campaign's series would reach: its filter, minus who already received it."""
    return _found(
        await GetFollowUpSummaryQuery(repo, planner).execute(campaign_id), _CAMPAIGN_OR_OCCURRENCE_NOT_FOUND
    )


@campaigns_router.post(
    "/mail-campaigns/{campaign_id}/follow-up",
    response_model=MailCampaignResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="create_mail_follow_up",
)
async def create_mail_follow_up(
    campaign_id: int, body: CreateFollowUpRequest, user: MailingManager, repo: CampaignRepo, planner: Planner
):
    command = CreateFollowUpCampaignCommand(repo, planner)
    return _found(await command.execute(campaign_id, body, user.email), _CAMPAIGN_OR_OCCURRENCE_NOT_FOUND)


@campaigns_router.get(
    "/occurrences/{occurrence_id}/mail-series",
    response_model=list[MailSeriesResponse],
    operation_id="get_mail_series",
)
async def get_mail_series(occurrence_id: int, _: MailingManager, repo: CampaignRepo):
    return await GetMailSeriesQuery(repo).execute(occurrence_id)


@campaigns_router.get(
    "/occurrences/{occurrence_id}/mail-contacts",
    response_model=MailContactsResponse,
    operation_id="get_mail_contacts",
)
async def get_mail_contacts(
    occurrence_id: int,
    _: MailingManager,
    audience: Audience,
    repo: CampaignRepo,
    suppressions: SuppressionRepo,
):
    return _found(
        await GetMailContactsQuery(audience, repo, suppressions).execute(occurrence_id),
        HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Occurrence not found"),
    )


# ── Suppressions (admin) ──────────────────────────────────
@campaigns_router.get(
    "/mail-suppressions", response_model=list[MailSuppressionResponse], operation_id="get_mail_suppressions"
)
async def get_mail_suppressions(_: MailingManager, suppressions: SuppressionRepo):
    return await GetMailSuppressionsQuery(suppressions).execute()


@campaigns_router.post(
    "/mail-suppressions",
    response_model=MailSuppressionResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="add_mail_suppression",
)
async def add_mail_suppression(
    body: MailSuppressionRequest, _: MailingManager, suppressions: SuppressionRepo
):
    return await AddMailSuppressionCommand(suppressions).execute(body)


@campaigns_router.delete(
    "/mail-suppressions/{email}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="remove_mail_suppression",
)
async def remove_mail_suppression(email: str, _: MailingManager, suppressions: SuppressionRepo):
    if not await RemoveMailSuppressionCommand(suppressions).execute(email):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Email not suppressed")


# ── Unsubscribe (public, no account) ──────────────────────
RateLimit = Annotated[RateLimiter, Depends(get_rate_limiter)]
ClientKey = Annotated[str, Depends(get_client_key)]
_UNKNOWN_LINK = HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ce lien n'est pas valide")


@public_unsubscribe_router.get(
    "/public/unsubscribe/{token}", response_model=UnsubscribeResponse, operation_id="get_unsubscribe"
)
async def get_unsubscribe(
    token: str, client: ClientKey, repo: CampaignRepo, suppressions: SuppressionRepo, rate_limiter: RateLimit
):
    return _found(
        await GetUnsubscribeQuery(repo, suppressions, rate_limiter).execute(client, token), _UNKNOWN_LINK
    )


@public_unsubscribe_router.post(
    "/public/unsubscribe/{token}", response_model=UnsubscribeResponse, operation_id="unsubscribe"
)
async def unsubscribe(
    token: str, client: ClientKey, repo: CampaignRepo, suppressions: SuppressionRepo, rate_limiter: RateLimit
):
    """The page's button, and mail clients' one-click (`List-Unsubscribe=One-Click` form body, ignored)."""
    return _found(
        await UnsubscribeCommand(repo, suppressions, rate_limiter).execute(client, token), _UNKNOWN_LINK
    )
