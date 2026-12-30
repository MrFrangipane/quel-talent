from app.content.domain.repositories.content_repository import ContentRepository
from app.mailing.application.dto.mailing_dto import (
    MailTemplateRequest,
    MailTemplateResponse,
    to_template_response,
)
from app.mailing.domain.models.mail_template import MailTemplate
from app.mailing.domain.models.recipient import allowed_variable_names
from app.mailing.domain.repositories.template_repository import MailTemplateRepository
from app.mailing.domain.services.mail_media import MailMedia
from app.mailing.domain.services.mail_renderer import MailRenderer
from app.shared.domain.errors import AlreadyExists, BusinessRuleViolation, NotFound


async def _validate(
    repo: MailTemplateRepository,
    renderer: MailRenderer,
    contents: ContentRepository,
    media: MailMedia,
    body: MailTemplateRequest,
    template_id: int | None,
) -> str:
    """The trimmed name. Raises when the name is taken or the template cannot be rendered. The fields of any
    edition are accepted; the preview and the sending check those of theirs."""
    name = body.name.strip()
    if not name:
        raise BusinessRuleViolation("Le nom est obligatoire")
    homonym = await repo.find_template_by_name(name)
    if homonym is not None and homonym.id != template_id:
        raise AlreadyExists("Un modèle porte déjà ce nom")
    allowed = allowed_variable_names(await contents.get_all_fields(), await media.get_addresses())
    problems = renderer.check(body.subject, body.body_mjml, allowed)
    if problems:
        raise BusinessRuleViolation("\n".join(problems))
    return name


class CreateMailTemplateCommand:
    def __init__(
        self,
        repo: MailTemplateRepository,
        renderer: MailRenderer,
        contents: ContentRepository,
        media: MailMedia,
    ):
        self._repo = repo
        self._renderer = renderer
        self._contents = contents
        self._media = media

    async def execute(self, body: MailTemplateRequest, author_email: str) -> MailTemplateResponse:
        name = await _validate(self._repo, self._renderer, self._contents, self._media, body, None)
        template = await self._repo.save_template(
            MailTemplate(
                name=name,
                subject=body.subject,
                body_mjml=body.body_mjml,
                preview_scope=body.preview_scope,
                updated_by_email=author_email,
            )
        )
        return to_template_response(template)


class UpdateMailTemplateCommand:
    def __init__(
        self,
        repo: MailTemplateRepository,
        renderer: MailRenderer,
        contents: ContentRepository,
        media: MailMedia,
    ):
        self._repo = repo
        self._renderer = renderer
        self._contents = contents
        self._media = media

    async def execute(
        self, template_id: int, body: MailTemplateRequest, author_email: str
    ) -> MailTemplateResponse:
        template = await self._repo.find_template_by_id(template_id)
        if template is None:
            raise NotFound("Template not found")
        template.name = await _validate(
            self._repo, self._renderer, self._contents, self._media, body, template_id
        )
        template.subject = body.subject
        template.body_mjml = body.body_mjml
        template.preview_scope = body.preview_scope
        template.updated_by_email = author_email
        return to_template_response(await self._repo.save_template(template))


class DeleteMailTemplateCommand:
    """Campaigns already sent keep their own copy of the template."""

    def __init__(self, repo: MailTemplateRepository):
        self._repo = repo

    async def execute(self, template_id: int) -> None:
        if not await self._repo.delete_template(template_id):
            raise NotFound("Template not found")
