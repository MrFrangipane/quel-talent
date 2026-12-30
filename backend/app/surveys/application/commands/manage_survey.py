from app.shared.domain.errors import AlreadyExists, BusinessRuleViolation, NotFound
from app.surveys.application.dto.surveys_dto import CreateSurveyRequest, SurveyResponse, UpdateSurveyRequest
from app.surveys.application.survey_mapping import to_domain_definition, to_survey_response
from app.surveys.domain.models.survey import Survey
from app.surveys.domain.repositories.survey_repository import SurveyRepository
from app.surveys.domain.services.survey_audience import SurveyAudience


async def _check_edition(audience: SurveyAudience, edition_id: int) -> None:
    if not await audience.edition_exists(edition_id):
        raise BusinessRuleViolation("Édition inconnue")


class CreateSurveyCommand:
    def __init__(self, repo: SurveyRepository, audience: SurveyAudience):
        self._repo = repo
        self._audience = audience

    async def execute(self, body: CreateSurveyRequest) -> SurveyResponse:
        if await self._repo.find_survey_by_slug(body.slug, include_deleted=True):
            raise AlreadyExists("Un questionnaire utilise déjà cet identifiant")
        await _check_edition(self._audience, body.edition_id)
        survey = await self._repo.save_survey(
            Survey(
                slug=body.slug,
                title=body.title.strip(),
                edition_id=body.edition_id,
                definition=to_domain_definition(body.definition),
            )
        )
        return to_survey_response(survey, 0)


class UpdateSurveyCommand:
    def __init__(self, repo: SurveyRepository, audience: SurveyAudience):
        self._repo = repo
        self._audience = audience

    async def execute(self, slug: str, body: UpdateSurveyRequest) -> SurveyResponse:
        survey = await self._repo.find_survey_by_slug(slug, include_deleted=True)
        if survey is None:
            raise NotFound("Survey not found")
        await _check_edition(self._audience, body.edition_id)
        survey.title = body.title.strip()
        survey.edition_id = body.edition_id
        survey.definition = to_domain_definition(body.definition)
        survey = await self._repo.save_survey(survey)
        return to_survey_response(survey, await self._repo.count_answers(survey.id))


class SetSurveyFlagCommand:
    """Lock/unlock answers or soft delete/restore a survey."""

    def __init__(self, repo: SurveyRepository):
        self._repo = repo

    async def execute(
        self, slug: str, *, answers_locked: bool | None = None, deleted: bool | None = None
    ) -> SurveyResponse:
        survey = await self._repo.find_survey_by_slug(slug, include_deleted=True)
        if survey is None:
            raise NotFound("Survey not found")
        if answers_locked is not None:
            survey.answers_locked = answers_locked
        if deleted is not None:
            survey.is_deleted = deleted
        survey = await self._repo.save_survey(survey)
        return to_survey_response(survey, await self._repo.count_answers(survey.id))
