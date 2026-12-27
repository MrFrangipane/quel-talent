from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.identity.dependencies import require_admin
from app.identity.domain.models.user import User
from app.mailing.application.commands.manage_campaign import (
    CancelMailCampaignCommand,
    CreateMailCampaignCommand,
    RetryMailCampaignCommand,
)
from app.mailing.application.commands.save_template import (
    CreateMailTemplateCommand,
    DeleteMailTemplateCommand,
    UpdateMailTemplateCommand,
)
from app.mailing.application.commands.send_test_mail import SendTestMailCommand
from app.mailing.application.dto.mailing_dto import (
    CreateMailCampaignRequest,
    MailCampaignDetailResponse,
    MailCampaignResponse,
    MailDeliveryContentResponse,
    MailPreviewRequest,
    MailPreviewResponse,
    MailRecipientsSummaryRequest,
    MailRecipientsSummaryResponse,
    MailSenderResponse,
    MailTemplateRequest,
    MailTemplateResponse,
    MailTemplateSummaryResponse,
    MailVariableResponse,
    SendTestMailRequest,
    SendTestMailResponse,
)
from app.mailing.application.queries.get_campaigns import (
    GetMailCampaignQuery,
    GetMailCampaignsQuery,
    GetMailDeliveryQuery,
)
from app.mailing.application.queries.get_recipients_summary import GetMailRecipientsSummaryQuery
from app.mailing.application.queries.get_templates import (
    GetMailTemplateQuery,
    GetMailTemplatesQuery,
    GetMailVariablesQuery,
)
from app.mailing.application.queries.preview_template import PreviewMailTemplateQuery
from app.mailing.dependencies import (
    get_mail_audience,
    get_mail_campaign_repo,
    get_mail_identity,
    get_mail_renderer,
    get_mail_sender,
    get_mail_template_repo,
)
from app.mailing.domain.repositories.campaign_repository import MailCampaignRepository
from app.mailing.domain.repositories.template_repository import MailTemplateRepository
from app.mailing.domain.services.mail_audience import MailAudience
from app.mailing.domain.services.mail_renderer import MailRenderer
from app.mailing.domain.services.mail_sender import MailIdentity, MailSender

templates_router = APIRouter()
campaigns_router = APIRouter()

Admin = Annotated[User, Depends(require_admin)]
TemplateRepo = Annotated[MailTemplateRepository, Depends(get_mail_template_repo)]
CampaignRepo = Annotated[MailCampaignRepository, Depends(get_mail_campaign_repo)]
Renderer = Annotated[MailRenderer, Depends(get_mail_renderer)]
Audience = Annotated[MailAudience, Depends(get_mail_audience)]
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
async def get_mail_templates(_: Admin, repo: TemplateRepo):
    return await GetMailTemplatesQuery(repo).execute()


@templates_router.get(
    "/mail-templates/{template_id}", response_model=MailTemplateResponse, operation_id="get_mail_template"
)
async def get_mail_template(template_id: int, _: Admin, repo: TemplateRepo):
    return _found(await GetMailTemplateQuery(repo).execute(template_id))


@templates_router.post(
    "/mail-templates",
    response_model=MailTemplateResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="create_mail_template",
)
async def create_mail_template(
    body: MailTemplateRequest, user: Admin, repo: TemplateRepo, renderer: Renderer
):
    return await CreateMailTemplateCommand(repo, renderer).execute(body, user.email)


@templates_router.put(
    "/mail-templates/{template_id}", response_model=MailTemplateResponse, operation_id="update_mail_template"
)
async def update_mail_template(
    template_id: int, body: MailTemplateRequest, user: Admin, repo: TemplateRepo, renderer: Renderer
):
    return _found(await UpdateMailTemplateCommand(repo, renderer).execute(template_id, body, user.email))


@templates_router.delete(
    "/mail-templates/{template_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="delete_mail_template",
)
async def delete_mail_template(template_id: int, _: Admin, repo: TemplateRepo):
    if not await DeleteMailTemplateCommand(repo).execute(template_id):
        raise _TEMPLATE_NOT_FOUND


@templates_router.post(
    "/mail-templates/preview", response_model=MailPreviewResponse, operation_id="preview_mail_template"
)
async def preview_mail_template(body: MailPreviewRequest, _: Admin, audience: Audience, renderer: Renderer):
    return _found(await PreviewMailTemplateQuery(audience, renderer).execute(body), _OCCURRENCE_NOT_FOUND)


@templates_router.get(
    "/mail-variables", response_model=list[MailVariableResponse], operation_id="get_mail_variables"
)
async def get_mail_variables(_: Admin):
    return GetMailVariablesQuery().execute()


# ── Campaigns ─────────────────────────────────────────────
_CAMPAIGN_NOT_FOUND = HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Campaign not found")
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
    _: Admin,
    audience: Audience,
    templates: TemplateRepo,
    renderer: Renderer,
):
    return _found(
        await GetMailRecipientsSummaryQuery(audience, templates, renderer).execute(body),
        _TEMPLATE_OR_OCCURRENCE_NOT_FOUND,
    )


@campaigns_router.get("/mail-sender", response_model=MailSenderResponse, operation_id="get_mail_sender")
async def get_mail_sender_info(_: Admin, sender: Sender, identity: Identity):
    return MailSenderResponse(
        name=sender.name, delivers=sender.delivers, from_email=identity.email, from_name=identity.name
    )


@campaigns_router.post(
    "/mail-campaigns/test", response_model=SendTestMailResponse, operation_id="send_test_mail"
)
async def send_test_mail(
    body: SendTestMailRequest,
    user: Admin,
    audience: Audience,
    templates: TemplateRepo,
    renderer: Renderer,
    sender: Sender,
    identity: Identity,
):
    command = SendTestMailCommand(audience, templates, renderer, sender, identity)
    return _found(await command.execute(body, user.email), _TEMPLATE_OR_OCCURRENCE_NOT_FOUND)


@campaigns_router.post(
    "/mail-campaigns",
    response_model=MailCampaignResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="create_mail_campaign",
)
async def create_mail_campaign(
    body: CreateMailCampaignRequest,
    user: Admin,
    repo: CampaignRepo,
    audience: Audience,
    templates: TemplateRepo,
    renderer: Renderer,
):
    command = CreateMailCampaignCommand(repo, audience, templates, renderer)
    return _found(await command.execute(body, user.email), _TEMPLATE_OR_OCCURRENCE_NOT_FOUND)


@campaigns_router.get(
    "/mail-campaigns", response_model=list[MailCampaignResponse], operation_id="get_mail_campaigns"
)
async def get_mail_campaigns(_: Admin, repo: CampaignRepo):
    return await GetMailCampaignsQuery(repo).execute()


@campaigns_router.get(
    "/mail-campaigns/{campaign_id}",
    response_model=MailCampaignDetailResponse,
    operation_id="get_mail_campaign",
)
async def get_mail_campaign(campaign_id: int, _: Admin, repo: CampaignRepo):
    return _found(await GetMailCampaignQuery(repo).execute(campaign_id), _CAMPAIGN_NOT_FOUND)


@campaigns_router.get(
    "/mail-campaigns/{campaign_id}/deliveries/{delivery_id}",
    response_model=MailDeliveryContentResponse,
    operation_id="get_mail_delivery",
)
async def get_mail_delivery(campaign_id: int, delivery_id: int, _: Admin, repo: CampaignRepo):
    return _found(
        await GetMailDeliveryQuery(repo).execute(campaign_id, delivery_id),
        HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Delivery not found"),
    )


@campaigns_router.post(
    "/mail-campaigns/{campaign_id}/retry",
    response_model=MailCampaignResponse,
    operation_id="retry_mail_campaign",
)
async def retry_mail_campaign(campaign_id: int, _: Admin, repo: CampaignRepo):
    return _found(await RetryMailCampaignCommand(repo).execute(campaign_id), _CAMPAIGN_NOT_FOUND)


@campaigns_router.post(
    "/mail-campaigns/{campaign_id}/cancel",
    response_model=MailCampaignResponse,
    operation_id="cancel_mail_campaign",
)
async def cancel_mail_campaign(campaign_id: int, _: Admin, repo: CampaignRepo):
    return _found(await CancelMailCampaignCommand(repo).execute(campaign_id), _CAMPAIGN_NOT_FOUND)
