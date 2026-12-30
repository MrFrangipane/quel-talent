from pathlib import Path
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.content.dependencies import get_content_repo
from app.content.domain.repositories.content_repository import ContentRepository
from app.events.dependencies import get_edition_repo, get_event_repo
from app.events.domain.repositories.event_repository import EditionRepository, EventRepository
from app.mailing.dependencies import get_mail_template_repo
from app.mailing.domain.repositories.template_repository import MailTemplateRepository
from app.media.domain.repositories.media_repository import MediaRepository
from app.media.domain.services.media_links import MediaLinks
from app.media.domain.services.ports import MediaPreparer, MediaStorage, MediaUsage
from app.media.infrastructure.files.local_media_storage import LocalMediaStorage
from app.media.infrastructure.files.pillow_media_preparer import PillowMediaPreparer
from app.media.infrastructure.gateways.contexts_media_usage import ContextsMediaUsage
from app.media.infrastructure.persistence.sqlalchemy_media_repository import SqlAlchemyMediaRepository
from app.shared.dependencies import get_db_session
from app.ticketing.dependencies import get_team_repo
from app.ticketing.domain.repositories.attendee_repository import TeamRepository


async def get_media_repo(session: Annotated[AsyncSession, Depends(get_db_session)]) -> MediaRepository:
    return SqlAlchemyMediaRepository(session)


async def get_media_usage(
    events: Annotated[EventRepository, Depends(get_event_repo)],
    editions: Annotated[EditionRepository, Depends(get_edition_repo)],
    teams: Annotated[TeamRepository, Depends(get_team_repo)],
    templates: Annotated[MailTemplateRepository, Depends(get_mail_template_repo)],
    contents: Annotated[ContentRepository, Depends(get_content_repo)],
) -> MediaUsage:
    return ContextsMediaUsage(events, editions, teams, templates, contents)


def get_media_storage() -> MediaStorage:
    return LocalMediaStorage(Path(settings.upload_path))


def get_media_preparer() -> MediaPreparer:
    return PillowMediaPreparer()


def get_media_links() -> MediaLinks:
    return MediaLinks(settings.home_url)
