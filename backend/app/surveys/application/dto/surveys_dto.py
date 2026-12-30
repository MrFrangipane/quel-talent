import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.organizations.application.dto.branding_dto import PublicOrganizationResponse

QuestionTypeLiteral = Literal["boolean", "checkboxes", "radio", "rank", "select", "text", "textarea"]
OperatorLiteral = Literal["equals", "not_equals", "contains", "is_true", "is_false"]


# ── Definition (shared in and out) ────────────────────────
class SurveyVisibleIf(BaseModel):
    question_key: str
    operator: OperatorLiteral
    value: Any | None = None


class SurveyQuestionOption(BaseModel):
    label: str
    value: str
    tooltip: str | None = None


class SurveyQuestion(BaseModel):
    key: str = Field(min_length=1)
    label: str
    type: QuestionTypeLiteral
    required: bool = False
    placeholder: str | None = None
    tooltip: str | None = None
    options: list[SurveyQuestionOption] | None = None
    visible_if: SurveyVisibleIf | None = None


class SurveyPage(BaseModel):
    key: str = Field(min_length=1)
    title: str | None = None
    description: str | None = None
    visible_if: SurveyVisibleIf | None = None
    questions: list[SurveyQuestion] = []


class SurveyDefinition(BaseModel):
    description: str | None = None
    pages: list[SurveyPage]


# ── Inbound ───────────────────────────────────────────────
class CreateSurveyRequest(BaseModel):
    slug: str = Field(min_length=1, max_length=255, pattern=r"^[a-z0-9][a-z0-9\-_]*$")
    title: str = Field(min_length=1, max_length=255)
    edition_id: int
    definition: SurveyDefinition


class UpdateSurveyRequest(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    edition_id: int
    definition: SurveyDefinition


class SurveyAnswersLockRequest(BaseModel):
    answers_locked: bool


class OrderLookupRequest(BaseModel):
    order_id: int


class AttendeeAnswersRequest(BaseModel):
    order_id: int
    attendee_id: str


class SaveAnswersRequest(BaseModel):
    order_id: int
    attendee_id: str
    answers: dict[str, Any]


# ── Outbound ──────────────────────────────────────────────
class SurveyResponse(BaseModel):
    id: int
    slug: str
    title: str
    edition_id: int
    definition: SurveyDefinition
    answers_locked: bool
    is_deleted: bool
    answers_count: int


class PublicSurveyResponse(BaseModel):
    organization: PublicOrganizationResponse
    slug: str
    title: str
    definition: SurveyDefinition
    answers_locked: bool


class SurveyAttendeeChoice(BaseModel):
    attendee_id: str
    display_name: str


class OrderLookupResponse(BaseModel):
    attendees: list[SurveyAttendeeChoice]


class AttendeeAnswersResponse(BaseModel):
    answers: dict[str, Any] | None
    previous_answers_loaded: bool


class SavedAnswersResponse(BaseModel):
    attendee_id: str
    answers: dict[str, Any]
    updated_at: datetime.datetime | None


class AnswersTableResponse(BaseModel):
    columns: list[str]
    rows: list[dict[str, str]]
