from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.events.dependencies import get_occurrence_repo
from app.events.domain.repositories.event_repository import OccurrenceRepository
from app.shared.dependencies import get_db_session, get_ticketing_catalog
from app.shared.domain.services.ticketing_catalog import TicketingCatalog
from app.surveys.domain.repositories.survey_repository import SurveyRepository
from app.surveys.domain.services.survey_audience import SurveyAudience
from app.surveys.infrastructure.gateways.ticketing_survey_audience import TicketingSurveyAudience
from app.surveys.infrastructure.persistence.sqlalchemy_survey_repository import SqlAlchemySurveyRepository


async def get_survey_repo(session: Annotated[AsyncSession, Depends(get_db_session)]) -> SurveyRepository:
    return SqlAlchemySurveyRepository(session)


async def get_survey_audience(
    occurrence_repo: Annotated[OccurrenceRepository, Depends(get_occurrence_repo)],
    catalog: Annotated[TicketingCatalog, Depends(get_ticketing_catalog)],
) -> SurveyAudience:
    return TicketingSurveyAudience(occurrence_repo, catalog)
