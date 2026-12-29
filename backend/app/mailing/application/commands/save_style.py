from app.mailing.application.dto.mailing_dto import MailStyleRequest, MailStyleResponse, to_style_response
from app.mailing.domain.models.mail_style import MailStyle
from app.mailing.domain.repositories.style_repository import MailStyleRepository


class GetMailStyleQuery:
    def __init__(self, repo: MailStyleRepository):
        self._repo = repo

    async def execute(self) -> MailStyleResponse:
        return to_style_response(await self._repo.get_style())


class SaveMailStyleCommand:
    """For the emails written from now on: those already queued keep their look."""

    def __init__(self, repo: MailStyleRepository):
        self._repo = repo

    async def execute(self, body: MailStyleRequest) -> MailStyleResponse:
        style = MailStyle(**body.model_dump())
        await self._repo.save_style(style)
        return to_style_response(style)
