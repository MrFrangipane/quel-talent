from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import StreamingResponse

from app.identity.dependencies import require_permission
from app.identity.domain.models.permission import Permission
from app.identity.domain.models.user import User
from app.organizations.application.queries.get_public_organization import GetPublicOrganizationQuery
from app.organizations.dependencies import get_public_organization
from app.shared.dependencies import get_client_key, get_rate_limiter
from app.shared.domain.services.rate_limiter import RateLimiter
from app.surveys.application.commands.answer_survey import (
    LoadAttendeeAnswersCommand,
    LookupOrderCommand,
    SaveAnswersCommand,
)
from app.surveys.application.commands.manage_survey import (
    CreateSurveyCommand,
    SetSurveyFlagCommand,
    UpdateSurveyCommand,
)
from app.surveys.application.dto.surveys_dto import (
    AnswersTableResponse,
    AttendeeAnswersRequest,
    AttendeeAnswersResponse,
    CreateSurveyRequest,
    OrderLookupRequest,
    OrderLookupResponse,
    PublicSurveyResponse,
    SaveAnswersRequest,
    SavedAnswersResponse,
    SurveyAnswersLockRequest,
    SurveyResponse,
    UpdateSurveyRequest,
)
from app.surveys.application.queries.get_survey_answers import (
    CsvExport,
    GetMissingAnswersQuery,
    GetSurveyAnswersQuery,
)
from app.surveys.application.queries.get_surveys import GetPublicSurveyQuery, GetSurveyQuery, GetSurveysQuery
from app.surveys.dependencies import get_survey_audience, get_survey_repo
from app.surveys.domain.repositories.survey_repository import SurveyRepository
from app.surveys.domain.services.survey_audience import SurveyAudience

surveys_router = APIRouter()
public_surveys_router = APIRouter()

Repo = Annotated[SurveyRepository, Depends(get_survey_repo)]
Audience = Annotated[SurveyAudience, Depends(get_survey_audience)]
SurveyReader = Annotated[User, Depends(require_permission(Permission.READ_SURVEYS))]
SurveyManager = Annotated[User, Depends(require_permission(Permission.MANAGE_SURVEYS))]
SurveyAnswersManager = Annotated[User, Depends(require_permission(Permission.MANAGE_SURVEY_ANSWERS))]

_CSV = {200: {"content": {"text/csv": {}}}}


def _csv_response(export: CsvExport) -> StreamingResponse:
    return StreamingResponse(
        iter([export.content]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(export.filename)}"},
    )


# ── Management (members) ──────────────────────────────────
@surveys_router.get(
    "/editions/{edition_id}/surveys", response_model=list[SurveyResponse], operation_id="get_surveys"
)
async def get_surveys(
    edition_id: int, _: SurveyReader, repo: Repo, include_deleted: Annotated[bool, Query()] = False
):
    return await GetSurveysQuery(repo).execute(edition_id, include_deleted)


@surveys_router.post(
    "/surveys",
    response_model=SurveyResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="create_survey",
)
async def create_survey(body: CreateSurveyRequest, _: SurveyManager, repo: Repo, audience: Audience):
    return await CreateSurveyCommand(repo, audience).execute(body)


@surveys_router.get("/surveys/{slug}", response_model=SurveyResponse, operation_id="get_survey")
async def get_survey(slug: str, _: SurveyReader, repo: Repo):
    return await GetSurveyQuery(repo).execute(slug)


@surveys_router.put("/surveys/{slug}", response_model=SurveyResponse, operation_id="update_survey")
async def update_survey(
    slug: str, body: UpdateSurveyRequest, _: SurveyManager, repo: Repo, audience: Audience
):
    return await UpdateSurveyCommand(repo, audience).execute(slug, body)


@surveys_router.put(
    "/surveys/{slug}/answers-lock", response_model=SurveyResponse, operation_id="set_survey_lock"
)
async def set_survey_lock(slug: str, body: SurveyAnswersLockRequest, _: SurveyAnswersManager, repo: Repo):
    return await SetSurveyFlagCommand(repo).execute(slug, answers_locked=body.answers_locked)


@surveys_router.post(
    "/surveys/{slug}/mark-deleted", response_model=SurveyResponse, operation_id="mark_survey_deleted"
)
async def mark_survey_deleted(slug: str, _: SurveyManager, repo: Repo):
    return await SetSurveyFlagCommand(repo).execute(slug, deleted=True)


@surveys_router.post("/surveys/{slug}/restore", response_model=SurveyResponse, operation_id="restore_survey")
async def restore_survey(slug: str, _: SurveyManager, repo: Repo):
    return await SetSurveyFlagCommand(repo).execute(slug, deleted=False)


@surveys_router.get(
    "/surveys/{slug}/answers", response_model=AnswersTableResponse, operation_id="get_survey_answers"
)
async def get_survey_answers(slug: str, _: SurveyAnswersManager, repo: Repo, audience: Audience):
    return await GetSurveyAnswersQuery(repo, audience).execute(slug)


@surveys_router.get(
    "/surveys/{slug}/answers/csv",
    response_class=StreamingResponse,
    responses=_CSV,
    operation_id="export_survey_answers_csv",
)
async def export_survey_answers_csv(slug: str, _: SurveyAnswersManager, repo: Repo, audience: Audience):
    return _csv_response(await GetSurveyAnswersQuery(repo, audience).execute_csv(slug))


@surveys_router.get(
    "/surveys/{slug}/missing-answers",
    response_model=AnswersTableResponse,
    operation_id="get_survey_missing_answers",
)
async def get_survey_missing_answers(slug: str, _: SurveyAnswersManager, repo: Repo, audience: Audience):
    return await GetMissingAnswersQuery(repo, audience).execute(slug)


@surveys_router.get(
    "/surveys/{slug}/missing-answers/csv",
    response_class=StreamingResponse,
    responses=_CSV,
    operation_id="export_survey_missing_answers_csv",
)
async def export_survey_missing_answers_csv(
    slug: str, _: SurveyAnswersManager, repo: Repo, audience: Audience
):
    return _csv_response(await GetMissingAnswersQuery(repo, audience).execute_csv(slug))


# ── Public (ticket holders) ───────────────────────────────
# Deliberately anonymous: respondents are festival-goers without an account. They prove who they are
# with their HelloAsso order number, every call is rate-limited per client IP, and failures are logged.

RateLimit = Annotated[RateLimiter, Depends(get_rate_limiter)]
ClientKey = Annotated[str, Depends(get_client_key)]


@public_surveys_router.get(
    "/public/surveys/{slug}", response_model=PublicSurveyResponse, operation_id="get_public_survey"
)
async def get_public_survey(
    slug: str,
    repo: Repo,
    organization: Annotated[GetPublicOrganizationQuery, Depends(get_public_organization)],
):
    return await GetPublicSurveyQuery(repo, organization).execute(slug)


@public_surveys_router.post(
    "/public/surveys/{slug}/lookup", response_model=OrderLookupResponse, operation_id="lookup_survey_order"
)
async def lookup_survey_order(
    slug: str,
    body: OrderLookupRequest,
    repo: Repo,
    audience: Audience,
    rate_limiter: RateLimit,
    client: ClientKey,
):
    return await LookupOrderCommand(repo, audience, rate_limiter).execute(client, slug, body.order_id)


@public_surveys_router.post(
    "/public/surveys/{slug}/my-answers",
    response_model=AttendeeAnswersResponse,
    operation_id="load_survey_answers",
)
async def load_survey_answers(
    slug: str,
    body: AttendeeAnswersRequest,
    repo: Repo,
    audience: Audience,
    rate_limiter: RateLimit,
    client: ClientKey,
):
    return await LoadAttendeeAnswersCommand(repo, audience, rate_limiter).execute(
        client, slug, body.order_id, body.attendee_id
    )


@public_surveys_router.put(
    "/public/surveys/{slug}/my-answers",
    response_model=SavedAnswersResponse,
    operation_id="save_survey_answers",
)
async def save_survey_answers(
    slug: str,
    body: SaveAnswersRequest,
    repo: Repo,
    audience: Audience,
    rate_limiter: RateLimit,
    client: ClientKey,
):
    return await SaveAnswersCommand(repo, audience, rate_limiter).execute(client, slug, body)
