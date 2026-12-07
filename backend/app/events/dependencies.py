from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.events.domain.repositories.event_repository import EventRepository, OccurrenceRepository
from app.events.infrastructure.persistence.sqlalchemy_event_repository import (
    SqlAlchemyEventRepository,
    SqlAlchemyOccurrenceRepository,
)
from app.shared.dependencies import get_db_session


async def get_event_repo(session: Annotated[AsyncSession, Depends(get_db_session)]) -> EventRepository:
    return SqlAlchemyEventRepository(session)


async def get_occurrence_repo(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> OccurrenceRepository:
    return SqlAlchemyOccurrenceRepository(session)
