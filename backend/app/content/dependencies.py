from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.content.application.commands.manage_content import EditionContents
from app.content.domain.repositories.content_repository import ContentRepository
from app.content.infrastructure.persistence.sqlalchemy_content_repository import SqlAlchemyContentRepository
from app.events.dependencies import get_event_repo, get_occurrence_repo
from app.events.domain.repositories.event_repository import EventRepository, OccurrenceRepository
from app.shared.dependencies import get_db_session


async def get_content_repo(session: Annotated[AsyncSession, Depends(get_db_session)]) -> ContentRepository:
    return SqlAlchemyContentRepository(session)


async def get_edition_contents(
    repo: Annotated[ContentRepository, Depends(get_content_repo)],
    events: Annotated[EventRepository, Depends(get_event_repo)],
    occurrences: Annotated[OccurrenceRepository, Depends(get_occurrence_repo)],
) -> EditionContents:
    return EditionContents(repo, events, occurrences)
