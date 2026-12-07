from typing import Any

from app.surveys.domain.models.survey import (
    Question,
    QuestionType,
    SurveyDefinition,
    VisibleIf,
    VisibleIfOperator,
)


def _empty_answer(question: Question | None) -> Any:
    if question is not None and question.type in (QuestionType.CHECKBOXES, QuestionType.RANK):
        return []
    if question is not None and question.type == QuestionType.BOOLEAN:
        return False
    return ""


_MAX_CONDITION_DEPTH = 16


def evaluate_visible_if(
    definition: SurveyDefinition, condition: VisibleIf | None, answers: dict[str, Any], _depth: int = 0
) -> bool:
    """Same rules as the public survey page: a condition on a hidden question sees an empty answer."""
    if condition is None:
        return True
    if _depth > _MAX_CONDITION_DEPTH:  # circular conditions
        return False
    questions = {q.key: q for q in definition.questions}
    referenced = questions.get(condition.question_key)
    if (
        referenced is not None
        and referenced.visible_if is not None
        and not evaluate_visible_if(definition, referenced.visible_if, answers, _depth + 1)
    ):
        answer = _empty_answer(referenced)
    else:
        answer = answers.get(condition.question_key, _empty_answer(referenced))

    match condition.operator:
        case VisibleIfOperator.EQUALS:
            return answer == condition.value
        case VisibleIfOperator.NOT_EQUALS:
            return answer != condition.value
        case VisibleIfOperator.CONTAINS:
            if isinstance(answer, list):
                return condition.value in answer
            if isinstance(answer, str):
                return str(condition.value if condition.value is not None else "") in answer
            return False
        case VisibleIfOperator.IS_TRUE:
            return answer is True
        case VisibleIfOperator.IS_FALSE:
            return answer is False
    return False


def visible_question_keys(definition: SurveyDefinition, answers: dict[str, Any]) -> set[str]:
    keys: set[str] = set()
    for page in definition.pages:
        if not evaluate_visible_if(definition, page.visible_if, answers):
            continue
        for question in page.questions:
            if evaluate_visible_if(definition, question.visible_if, answers):
                keys.add(question.key)
    return keys


def keep_visible_answers(definition: SurveyDefinition, answers: dict[str, Any]) -> dict[str, Any]:
    """Drop answers to questions the respondent could not see (e.g. after changing an earlier answer)."""
    keys = visible_question_keys(definition, answers)
    return {key: value for key, value in answers.items() if key in keys}


def format_answer(answer: Any) -> str:
    """Spreadsheet-friendly rendering: lists joined with " | ", booleans as 1/0."""
    if answer is None:
        return ""
    if isinstance(answer, list):
        return " | ".join(str(value) for value in answer)
    if isinstance(answer, bool):
        return str(int(answer))
    return str(answer)
