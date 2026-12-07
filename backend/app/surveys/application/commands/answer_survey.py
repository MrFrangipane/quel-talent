from app.shared.domain.errors import ResourceLocked
from app.shared.domain.models.ticketing import TicketHolder
from app.surveys.application.dto.surveys_dto import (
    AttendeeAnswersResponse,
    OrderLookupResponse,
    SaveAnswersRequest,
    SavedAnswersResponse,
    SurveyAttendeeChoice,
)
from app.surveys.domain.models.survey import Survey, SurveyAnswer
from app.surveys.domain.repositories.survey_repository import SurveyRepository
from app.surveys.domain.services.rate_limiter import RateLimiter
from app.surveys.domain.services.survey_audience import SurveyAudience
from app.surveys.domain.services.visibility import keep_visible_answers


class _PublicSurveyUseCase:
    """Public use cases identify respondents by HelloAsso order number + attendee: every call is
    rate-limited per client and checks the attendee really belongs to the order."""

    def __init__(self, repo: SurveyRepository, audience: SurveyAudience, rate_limiter: RateLimiter):
        self._repo = repo
        self._audience = audience
        self._rate_limiter = rate_limiter

    async def _order_holders(
        self, client_key: str, slug: str, order_id: int
    ) -> tuple[Survey, list[TicketHolder]] | None:
        self._rate_limiter.check(client_key)
        survey = await self._repo.find_survey_by_slug(slug)
        if survey is None:
            return None
        holders = await self._audience.list_holders(survey.occurrence_id, order_id)
        if not holders:
            self._rate_limiter.record_failure(client_key, f"survey={slug} order={order_id}")
            return None
        return survey, holders

    async def _attendee_survey(
        self, client_key: str, slug: str, order_id: int, attendee_id: str
    ) -> Survey | None:
        found = await self._order_holders(client_key, slug, order_id)
        if found is None:
            return None
        survey, holders = found
        if attendee_id not in {h.id for h in holders}:
            self._rate_limiter.record_failure(client_key, f"survey={slug} order={order_id}")
            return None
        return survey


class LookupOrderCommand(_PublicSurveyUseCase):
    async def execute(self, client_key: str, slug: str, order_id: int) -> OrderLookupResponse | None:
        found = await self._order_holders(client_key, slug, order_id)
        if found is None:
            return None
        return OrderLookupResponse(
            attendees=[SurveyAttendeeChoice(attendee_id=h.id, display_name=h.display_name) for h in found[1]]
        )


class LoadAttendeeAnswersCommand(_PublicSurveyUseCase):
    async def execute(
        self, client_key: str, slug: str, order_id: int, attendee_id: str
    ) -> AttendeeAnswersResponse | None:
        survey = await self._attendee_survey(client_key, slug, order_id, attendee_id)
        if survey is None:
            return None
        answer = await self._repo.find_answer(survey.id, attendee_id)
        return AttendeeAnswersResponse(
            answers=answer.answers if answer else None, previous_answers_loaded=answer is not None
        )


class SaveAnswersCommand(_PublicSurveyUseCase):
    async def execute(
        self, client_key: str, slug: str, body: SaveAnswersRequest
    ) -> SavedAnswersResponse | None:
        survey = await self._attendee_survey(client_key, slug, body.order_id, body.attendee_id)
        if survey is None:
            return None
        if survey.answers_locked:
            raise ResourceLocked("Les réponses à ce questionnaire sont verrouillées")
        saved = await self._repo.save_answer(
            SurveyAnswer(
                survey_id=survey.id,
                attendee_id=body.attendee_id,
                answers=keep_visible_answers(survey.definition, body.answers),
            )
        )
        return SavedAnswersResponse(
            attendee_id=saved.attendee_id, answers=saved.answers, updated_at=saved.updated_at
        )
