from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.events.dependencies import get_occurrence_repo
from app.events.domain.repositories.event_repository import OccurrenceRepository
from app.shared.dependencies import get_db_session, get_ticketing_catalog
from app.shared.domain.services.ticketing_catalog import TicketingCatalog
from app.surveys.domain.repositories.survey_repository import SurveyRepository
from app.surveys.domain.services.rate_limiter import RateLimiter
from app.surveys.domain.services.survey_audience import SurveyAudience
from app.surveys.infrastructure.gateways.ticketing_survey_audience import TicketingSurveyAudience
from app.surveys.infrastructure.persistence.sqlalchemy_survey_repository import SqlAlchemySurveyRepository
from app.surveys.infrastructure.rate_limiting.in_memory_rate_limiter import InMemoryRateLimiter


async def get_survey_repo(session: Annotated[AsyncSession, Depends(get_db_session)]) -> SurveyRepository:
    return SqlAlchemySurveyRepository(session)


async def get_survey_audience(
    occurrence_repo: Annotated[OccurrenceRepository, Depends(get_occurrence_repo)],
    catalog: Annotated[TicketingCatalog, Depends(get_ticketing_catalog)],
) -> SurveyAudience:
    return TicketingSurveyAudience(occurrence_repo, catalog)


_rate_limiter: RateLimiter = InMemoryRateLimiter()


def get_rate_limiter() -> RateLimiter:
    return _rate_limiter


def get_client_key(request: Request) -> str:
    """Client IP: the last X-Forwarded-For entry, the one our reverse proxy adds. The entries before it
    (and `request.client`, which uvicorn reads from the first one) can be made up by the client."""
    forwarded_for = request.headers.get("x-forwarded-for")
    if forwarded_for:
        return forwarded_for.split(",")[-1].strip()
    return request.client.host if request.client else "unknown"
