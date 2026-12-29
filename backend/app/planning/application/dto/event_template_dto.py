from pydantic import BaseModel, Field, model_validator

from app.planning.application.dto.planning_dto import (
    ClockTime,
    Line,
    MissionPlanRequest,
    MissionResponse,
    Name,
    Note,
    PeopleNeeded,
    ShiftMinutes,
    format_time,
    parse_time,
)
from app.planning.application.dto.task_dto import TaskRequest, TaskResponse
from app.planning.domain.models.event_template import EventTemplate, MissionTemplateLine


class MissionTemplateLineDto(BaseModel):
    title: Name
    department_id: int | None = None
    # 0 is the day of the event, -1 the day after. None: no day.
    days_before: int | None = Field(default=None, ge=-365, le=365)
    start: ClockTime | None = None
    end: ClockTime | None = None
    # Cuts the period into shifts.
    every_minutes: ShiftMinutes | None = None
    place: Line = ""
    people_needed: PeopleNeeded | None = None
    note: Note = ""


class TaskTemplateLineDto(BaseModel):
    title: Name
    department_id: int | None = None
    days_before: int | None = Field(default=None, ge=-365, le=365)  # as above. None: no due date
    note: Note = ""


class EventTemplateRequest(BaseModel):
    """The lines replace those the template had. The missions stay in this order."""

    name: Name
    tasks: list[TaskTemplateLineDto] = Field(default=[], max_length=200)
    missions: list[MissionTemplateLineDto] = Field(default=[], max_length=100)


class EventTemplateResponse(BaseModel):
    """The tasks are in the order they are due."""

    id: int
    name: str
    tasks: list[TaskTemplateLineDto]
    missions: list[MissionTemplateLineDto]


class TemplateItemsRequest(BaseModel):
    """What is added to an edition from a template: all of it, or nothing."""

    tasks: list[TaskRequest] = Field(default=[], max_length=200)
    missions: list[MissionPlanRequest] = Field(default=[], max_length=100)

    @model_validator(mode="after")
    def _not_empty(self) -> "TemplateItemsRequest":
        if not self.tasks and not self.missions:
            raise ValueError("Give at least one task or mission")
        return self


class TemplateItemsResponse(BaseModel):
    tasks: list[TaskResponse]
    missions: list[MissionResponse]


def to_mission_line(line: MissionTemplateLineDto) -> MissionTemplateLine:
    times = {"start": parse_time(line.start), "end": parse_time(line.end)}
    return MissionTemplateLine(**{**line.model_dump(), **times})


def to_template_response(template: EventTemplate) -> EventTemplateResponse:
    return EventTemplateResponse(
        id=template.id,
        name=template.name,
        tasks=[
            TaskTemplateLineDto(
                title=line.title,
                department_id=line.department_id,
                days_before=line.days_before,
                note=line.note,
            )
            for line in template.tasks
        ],
        missions=[
            MissionTemplateLineDto(
                title=line.title,
                department_id=line.department_id,
                days_before=line.days_before,
                start=format_time(line.start),
                end=format_time(line.end),
                every_minutes=line.every_minutes,
                place=line.place,
                people_needed=line.people_needed,
                note=line.note,
            )
            for line in template.missions
        ],
    )
