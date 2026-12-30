import re

from app.content.domain.repositories.content_repository import ContentRepository
from app.events.domain.models.event import full_name
from app.events.domain.repositories.event_repository import EditionRepository, EventRepository
from app.mailing.domain.repositories.template_repository import MailTemplateRepository
from app.media.domain.models.media_file import MediaFile
from app.media.domain.services.ports import MediaUsage
from app.ticketing.domain.repositories.attendee_repository import TeamRepository


class ContextsMediaUsage(MediaUsage):
    """Asks the events, content, ticketing and mailing contexts."""

    def __init__(
        self,
        events: EventRepository,
        editions: EditionRepository,
        teams: TeamRepository,
        templates: MailTemplateRepository,
        contents: ContentRepository,
    ):
        self._events = events
        self._editions = editions
        self._teams = teams
        self._templates = templates
        self._contents = contents

    async def edition_exists(self, edition_id: int) -> bool:
        edition = await self._editions.find_edition_by_id(edition_id)
        return edition is not None and not edition.is_deleted

    async def users_of(self, file: MediaFile) -> list[str]:
        teams = [f"l'équipe {team.name}" for team in await self._teams.find_teams_by_image(file.token)]
        templates = [
            f"le modèle {template.name}"
            for template in await self._templates.get_all_templates()
            if _shows(template.subject + template.body_mjml, file)
        ]
        editions = [
            f"le contenu de {await self._name_of(content.edition_id)}"
            for content in await self._contents.find_edition_contents_by_image(file.token)
        ]
        return editions + teams + templates

    async def _name_of(self, edition_id: int) -> str:
        edition = await self._editions.find_edition_by_id(edition_id)
        assert edition is not None  # its content refers to it
        return full_name(await self._events.find_event_by_id(edition.event_id), edition)


def _shows(source: str, file: MediaFile) -> bool:
    """By its key (`media.plan`, `media["plan"]`, not `media.plan_2`), or by its address."""
    reference = rf"""\bmedia\s*(\.\s*|\[\s*["']){re.escape(file.key)}\b"""
    return file.token in source or re.search(reference, source) is not None
