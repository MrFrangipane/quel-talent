from app.associations.application.queries.get_public_association import GetPublicAssociationQuery
from app.shared.domain.errors import NotFound
from app.surveys.application.dto.surveys_dto import PublicSurveyResponse, SurveyResponse
from app.surveys.application.survey_mapping import to_public_survey_response, to_survey_response
from app.surveys.domain.repositories.survey_repository import SurveyRepository


class GetSurveysQuery:
    def __init__(self, repo: SurveyRepository):
        self._repo = repo

    async def execute(self, edition_id: int, include_deleted: bool) -> list[SurveyResponse]:
        return [
            to_survey_response(s, await self._repo.count_answers(s.id))
            for s in await self._repo.find_all_surveys(edition_id, include_deleted)
        ]


class GetSurveyQuery:
    def __init__(self, repo: SurveyRepository):
        self._repo = repo

    async def execute(self, slug: str) -> SurveyResponse:
        survey = await self._repo.find_survey_by_slug(slug, include_deleted=True)
        if survey is None:
            raise NotFound("Survey not found")
        return to_survey_response(survey, await self._repo.count_answers(survey.id))


class GetPublicSurveyQuery:
    def __init__(self, repo: SurveyRepository, association: GetPublicAssociationQuery):
        self._repo = repo
        self._association = association

    async def execute(self, slug: str) -> PublicSurveyResponse:
        survey = await self._repo.open_public_survey(slug)
        if survey is None:
            raise NotFound("Survey not found")
        return to_public_survey_response(survey, await self._association.execute())
