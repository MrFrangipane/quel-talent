from app.organizations.application.dto.branding_dto import PublicOrganizationResponse
from app.shared.domain.errors import BusinessRuleViolation
from app.surveys.application.dto.surveys_dto import (
    PublicSurveyResponse,
    SurveyResponse,
)
from app.surveys.application.dto.surveys_dto import (
    SurveyDefinition as SurveyDefinitionDto,
)
from app.surveys.domain.models.survey import InvalidSurveyDefinition, Survey, SurveyDefinition
from app.surveys.domain.services.definition_codec import definition_from_dict, definition_to_dict


def to_domain_definition(dto: SurveyDefinitionDto) -> SurveyDefinition:
    definition = definition_from_dict(dto.model_dump())
    try:
        definition.validate()
    except InvalidSurveyDefinition as error:
        raise BusinessRuleViolation(str(error)) from error
    return definition


def to_definition_dto(definition: SurveyDefinition) -> SurveyDefinitionDto:
    return SurveyDefinitionDto.model_validate(definition_to_dict(definition))


def to_survey_response(survey: Survey, answers_count: int) -> SurveyResponse:
    return SurveyResponse(
        id=survey.id,
        slug=survey.slug,
        title=survey.title,
        edition_id=survey.edition_id,
        definition=to_definition_dto(survey.definition),
        answers_locked=survey.answers_locked,
        is_deleted=survey.is_deleted,
        answers_count=answers_count,
    )


def to_public_survey_response(
    survey: Survey, organization: PublicOrganizationResponse
) -> PublicSurveyResponse:
    return PublicSurveyResponse(
        organization=organization,
        slug=survey.slug,
        title=survey.title,
        definition=to_definition_dto(survey.definition),
        answers_locked=survey.answers_locked,
    )
