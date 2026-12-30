from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.events.domain.repositories.event_repository import EditionRepository, EventRepository
from app.events.infrastructure.persistence.sqlalchemy_event_repository import (
    SqlAlchemyEditionRepository,
    SqlAlchemyEventRepository,
)
from app.shared.dependencies import get_db_session


async def get_event_repo(session: Annotated[AsyncSession, Depends(get_db_session)]) -> EventRepository:
    return SqlAlchemyEventRepository(session)


async def get_edition_repo(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> EditionRepository:
    return SqlAlchemyEditionRepository(session)
