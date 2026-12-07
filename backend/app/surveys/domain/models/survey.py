from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any


class QuestionType(StrEnum):
    BOOLEAN = "boolean"
    CHECKBOXES = "checkboxes"
    RADIO = "radio"
    RANK = "rank"
    SELECT = "select"
    TEXT = "text"
    TEXTAREA = "textarea"


CHOICE_TYPES = {QuestionType.CHECKBOXES, QuestionType.RADIO, QuestionType.RANK, QuestionType.SELECT}


class VisibleIfOperator(StrEnum):
    EQUALS = "equals"
    NOT_EQUALS = "not_equals"
    CONTAINS = "contains"
    IS_TRUE = "is_true"
    IS_FALSE = "is_false"


OPERATORS_WITH_VALUE = {VisibleIfOperator.EQUALS, VisibleIfOperator.NOT_EQUALS, VisibleIfOperator.CONTAINS}


class InvalidSurveyDefinition(ValueError):
    pass


@dataclass(frozen=True)
class VisibleIf:
    question_key: str
    operator: VisibleIfOperator
    value: Any = None


@dataclass(frozen=True)
class QuestionOption:
    label: str
    value: str
    tooltip: str | None = None


@dataclass(frozen=True)
class Question:
    key: str
    label: str
    type: QuestionType
    required: bool = False
    placeholder: str | None = None
    tooltip: str | None = None
    options: list[QuestionOption] | None = None
    visible_if: VisibleIf | None = None


@dataclass(frozen=True)
class Page:
    key: str
    questions: list[Question] = field(default_factory=list)
    title: str | None = None
    description: str | None = None
    visible_if: VisibleIf | None = None


@dataclass(frozen=True)
class SurveyDefinition:
    pages: list[Page]
    description: str | None = None

    @property
    def questions(self) -> list[Question]:
        return [question for page in self.pages for question in page.questions]

    def validate(self) -> None:
        """Raise InvalidSurveyDefinition when the definition is inconsistent."""
        if not self.pages:
            raise InvalidSurveyDefinition("Survey definition must define at least one page")
        page_keys = [page.key for page in self.pages]
        if len(page_keys) != len(set(page_keys)):
            raise InvalidSurveyDefinition("Survey page keys must be unique")
        question_keys = [question.key for question in self.questions]
        if len(question_keys) != len(set(question_keys)):
            raise InvalidSurveyDefinition("Survey question keys must be unique across all pages")

        conditions = [page.visible_if for page in self.pages] + [q.visible_if for q in self.questions]
        for condition in filter(None, conditions):
            if condition.operator in OPERATORS_WITH_VALUE and condition.value is None:
                raise InvalidSurveyDefinition(f"Operator '{condition.operator}' requires a value")
            if condition.operator not in OPERATORS_WITH_VALUE and condition.value is not None:
                raise InvalidSurveyDefinition(f"Operator '{condition.operator}' must not define a value")
        unknown = sorted(
            {c.question_key for c in conditions if c and c.question_key not in set(question_keys)}
        )
        if unknown:
            raise InvalidSurveyDefinition(
                "visible_if references unknown question keys: " + ", ".join(unknown)
            )

        for question in self.questions:
            if question.type in CHOICE_TYPES and not question.options:
                raise InvalidSurveyDefinition(f"Question type '{question.type}' requires options")
            if question.type not in CHOICE_TYPES and question.options is not None:
                raise InvalidSurveyDefinition(f"Question type '{question.type}' must not define options")


@dataclass
class Survey:
    slug: str
    title: str
    definition: SurveyDefinition
    occurrence_id: int
    answers_locked: bool = False
    is_deleted: bool = False
    id: int | None = None


@dataclass
class SurveyAnswer:
    """The answers of one ticket holder to one survey."""

    survey_id: int
    attendee_id: str
    answers: dict[str, Any]
    created_at: datetime | None = None
    updated_at: datetime | None = None
    id: int | None = None
