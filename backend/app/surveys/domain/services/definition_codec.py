from typing import Any

from app.surveys.domain.models.survey import (
    Page,
    Question,
    QuestionOption,
    QuestionType,
    SurveyDefinition,
    VisibleIf,
    VisibleIfOperator,
)


def _visible_if_from_dict(raw: dict | None) -> VisibleIf | None:
    if not raw:
        return None
    return VisibleIf(
        question_key=raw["question_key"], operator=VisibleIfOperator(raw["operator"]), value=raw.get("value")
    )


def definition_from_dict(raw: dict[str, Any]) -> SurveyDefinition:
    """Parse a stored definition. Legacy definitions with a flat `questions` list get a single page."""
    pages_raw = raw.get("pages") or [{"key": "main", "questions": raw.get("questions", [])}]
    return SurveyDefinition(
        description=raw.get("description"),
        pages=[
            Page(
                key=page["key"],
                title=page.get("title"),
                description=page.get("description"),
                visible_if=_visible_if_from_dict(page.get("visible_if")),
                questions=[
                    Question(
                        key=q["key"],
                        label=q["label"],
                        type=QuestionType(q["type"]),
                        required=q.get("required", False),
                        placeholder=q.get("placeholder"),
                        tooltip=q.get("tooltip"),
                        visible_if=_visible_if_from_dict(q.get("visible_if")),
                        options=None
                        if q.get("options") is None
                        else [
                            QuestionOption(label=o["label"], value=o["value"], tooltip=o.get("tooltip"))
                            for o in q["options"]
                        ],
                    )
                    for q in page.get("questions", [])
                ],
            )
            for page in pages_raw
        ],
    )


def _visible_if_to_dict(condition: VisibleIf | None) -> dict | None:
    if condition is None:
        return None
    return {
        "question_key": condition.question_key,
        "operator": condition.operator.value,
        "value": condition.value,
    }


def definition_to_dict(definition: SurveyDefinition) -> dict[str, Any]:
    return {
        "description": definition.description,
        "pages": [
            {
                "key": page.key,
                "title": page.title,
                "description": page.description,
                "visible_if": _visible_if_to_dict(page.visible_if),
                "questions": [
                    {
                        "key": q.key,
                        "label": q.label,
                        "type": q.type.value,
                        "required": q.required,
                        "placeholder": q.placeholder,
                        "tooltip": q.tooltip,
                        "visible_if": _visible_if_to_dict(q.visible_if),
                        "options": None
                        if q.options is None
                        else [{"label": o.label, "value": o.value, "tooltip": o.tooltip} for o in q.options],
                    }
                    for q in page.questions
                ],
            }
            for page in definition.pages
        ],
    }
