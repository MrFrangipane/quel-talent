import re

from app.content.domain.repositories.content_repository import ContentRepository
from app.events.domain.repositories.event_repository import OccurrenceRepository
from app.mailing.domain.repositories.template_repository import MailTemplateRepository
from app.media.domain.models.media_file import MediaFile
from app.media.domain.services.ports import MediaUsage
from app.ticketing.domain.repositories.attendee_repository import TeamRepository


class ContextsMediaUsage(MediaUsage):
    """Asks the events, content, ticketing and mailing contexts."""

    def __init__(
        self,
        occurrences: OccurrenceRepository,
        teams: TeamRepository,
        templates: MailTemplateRepository,
        contents: ContentRepository,
    ):
        self._occurrences = occurrences
        self._teams = teams
        self._templates = templates
        self._contents = contents

    async def occurrence_exists(self, occurrence_id: int) -> bool:
        occurrence = await self._occurrences.find_occurrence_by_id(occurrence_id)
        return occurrence is not None and not occurrence.is_deleted

    async def users_of(self, file: MediaFile) -> list[str]:
        teams = [f"l'équipe {team.name}" for team in await self._teams.find_teams_by_image(file.token)]
        templates = [
            f"le modèle {template.name}"
            for template in await self._templates.get_all_templates()
            if _shows(template.subject + template.body_mjml, file)
        ]
        editions = [
            f"le contenu de {c.name}" for c in await self._contents.find_editions_by_image(file.token)
        ]
        return editions + teams + templates


def _shows(source: str, file: MediaFile) -> bool:
    """By its key (`media.plan`, `media["plan"]`, not `media.plan_2`), or by its address."""
    reference = rf"""\bmedia\s*(\.\s*|\[\s*["']){re.escape(file.key)}\b"""
    return file.token in source or re.search(reference, source) is not None
