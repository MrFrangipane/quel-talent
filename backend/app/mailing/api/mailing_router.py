from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.identity.dependencies import require_admin
from app.identity.domain.models.user import User
from app.mailing.application.commands.save_template import (
    CreateMailTemplateCommand,
    DeleteMailTemplateCommand,
    UpdateMailTemplateCommand,
)
from app.mailing.application.dto.mailing_dto import (
    MailPreviewRequest,
    MailPreviewResponse,
    MailTemplateRequest,
    MailTemplateResponse,
    MailTemplateSummaryResponse,
    MailVariableResponse,
)
from app.mailing.application.queries.get_templates import (
    GetMailTemplateQuery,
    GetMailTemplatesQuery,
    GetMailVariablesQuery,
)
from app.mailing.application.queries.preview_template import PreviewMailTemplateQuery
from app.mailing.dependencies import get_mail_audience, get_mail_renderer, get_mail_template_repo
from app.mailing.domain.repositories.template_repository import MailTemplateRepository
from app.mailing.domain.services.mail_audience import MailAudience
from app.mailing.domain.services.mail_renderer import MailRenderer

templates_router = APIRouter()

Admin = Annotated[User, Depends(require_admin)]
TemplateRepo = Annotated[MailTemplateRepository, Depends(get_mail_template_repo)]
Renderer = Annotated[MailRenderer, Depends(get_mail_renderer)]
Audience = Annotated[MailAudience, Depends(get_mail_audience)]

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
