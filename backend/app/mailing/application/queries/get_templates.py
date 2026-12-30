from app.content.domain.repositories.content_repository import ContentRepository
from app.mailing.application.dto.mailing_dto import (
    MailTemplateResponse,
    MailTemplateSummaryResponse,
    MailVariableResponse,
    to_template_response,
    to_template_summary,
    to_variable_response,
)
from app.mailing.domain.models.recipient import MAIL_VARIABLES, field_variables
from app.mailing.domain.repositories.template_repository import MailTemplateRepository
from app.shared.domain.errors import NotFound


class GetMailTemplatesQuery:
    def __init__(self, repo: MailTemplateRepository):
        self._repo = repo

    async def execute(self) -> list[MailTemplateSummaryResponse]:
        return [to_template_summary(t) for t in await self._repo.get_all_templates()]


class GetMailTemplateQuery:
    def __init__(self, repo: MailTemplateRepository):
        self._repo = repo

    async def execute(self, template_id: int) -> MailTemplateResponse:
        template = await self._repo.find_template_by_id(template_id)
        if template is None:
            raise NotFound("Template not found")
        return to_template_response(template)


class GetMailVariablesQuery:
    """What a template may use, for the editor: with the fields of an edition, or of all of them."""

    def __init__(self, contents: ContentRepository):
        self._contents = contents

    async def execute(self, edition_id: int | None) -> list[MailVariableResponse]:
        fields = (
            await self._contents.get_all_fields()
            if edition_id is None
            else await self._contents.get_fields(edition_id)
        )
        return [to_variable_response(v) for v in (*MAIL_VARIABLES, *field_variables(fields))]
