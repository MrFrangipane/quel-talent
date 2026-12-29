from pydantic import BaseModel, Field

from app.planning.application.dto.planning_dto import Name, Note
from app.planning.domain.models.task_template import TaskTemplate


class TaskTemplateLineDto(BaseModel):
    title: Name
    department_id: int | None = None
    # 0 is the day of the event, -1 the day after. None: no due date.
    days_before: int | None = Field(default=None, ge=-365, le=365)
    note: Note = ""


class TaskTemplateRequest(BaseModel):
    """The lines replace those the template had."""

    name: Name
    lines: list[TaskTemplateLineDto] = Field(max_length=200)


class TaskTemplateResponse(BaseModel):
    """The lines are in the order they are due."""

    id: int
    name: str
    lines: list[TaskTemplateLineDto]


def to_template_response(template: TaskTemplate) -> TaskTemplateResponse:
    return TaskTemplateResponse(
        id=template.id,
        name=template.name,
        lines=[
            TaskTemplateLineDto(
                title=line.title,
                department_id=line.department_id,
                days_before=line.days_before,
                note=line.note,
            )
            for line in template.lines
        ],
    )
