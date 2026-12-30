from app.events.application.dto.events_dto import (
    CreateEditionRequest,
    EditionResponse,
    UpdateEditionRequest,
    to_edition_response,
)
from app.events.domain.models.event import Edition
from app.events.domain.repositories.event_repository import EditionRepository, EventRepository
from app.shared.domain.errors import AlreadyExists, NotFound


class CreateEditionCommand:
    def __init__(self, event_repo: EventRepository, repo: EditionRepository):
        self._event_repo = event_repo
        self._repo = repo

    async def execute(self, event_id: int, body: CreateEditionRequest) -> EditionResponse:
        if await self._event_repo.find_event_by_id(event_id) is None:
            raise NotFound("Event not found")
        if await self._repo.find_edition_by_name(event_id, body.name.strip()):
            raise AlreadyExists("Cette édition existe déjà pour cet évènement")
        saved = await self._repo.save_edition(
            Edition(event_id=event_id, name=body.name.strip(), date=body.date)
        )
        return to_edition_response(saved)


class UpdateEditionCommand:
    def __init__(self, repo: EditionRepository):
        self._repo = repo

    async def execute(self, edition_id: int, body: UpdateEditionRequest) -> EditionResponse:
        edition = await self._repo.find_edition_by_id(edition_id)
        if edition is None:
            raise NotFound("Edition not found")
        homonym = await self._repo.find_edition_by_name(edition.event_id, body.name.strip())
        if homonym and homonym.id != edition_id:
            raise AlreadyExists("Cette édition existe déjà pour cet évènement")
        edition.name = body.name.strip()
        edition.date = body.date
        edition.helloasso_slugs = list(dict.fromkeys(body.helloasso_slugs))
        edition.attendance_limit = body.attendance_limit
        edition.ticket_price = body.ticket_price
        edition.budget_security_margin_percent = body.budget_security_margin_percent
        return to_edition_response(await self._repo.save_edition(edition))


class SetEditionHelloAssoSlugsCommand:
    def __init__(self, repo: EditionRepository):
        self._repo = repo

    async def execute(self, edition_id: int, slugs: list[str]) -> EditionResponse:
        edition = await self._repo.find_edition_by_id(edition_id)
        if edition is None:
            raise NotFound("Edition not found")
        edition.helloasso_slugs = list(dict.fromkeys(slugs))
        return to_edition_response(await self._repo.save_edition(edition))


class SetEditionDeletedCommand:
    """Soft delete (`deleted=True`) or restore (`deleted=False`) an edition."""

    def __init__(self, repo: EditionRepository):
        self._repo = repo

    async def execute(self, edition_id: int, deleted: bool) -> EditionResponse:
        edition = await self._repo.find_edition_by_id(edition_id)
        if edition is None:
            raise NotFound("Edition not found")
        edition.is_deleted = deleted
        return to_edition_response(await self._repo.save_edition(edition))
