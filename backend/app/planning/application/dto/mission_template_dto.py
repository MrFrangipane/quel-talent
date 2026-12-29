from pydantic import BaseModel, Field

from app.planning.application.dto.planning_dto import (
    ClockTime,
    Line,
    Name,
    Note,
    PeopleNeeded,
    ShiftMinutes,
    format_time,
    parse_time,
)
from app.planning.domain.models.mission_template import MissionTemplate, MissionTemplateLine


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


class MissionTemplateRequest(BaseModel):
    """The lines replace those the template had, and stay in this order."""

    name: Name
    lines: list[MissionTemplateLineDto] = Field(max_length=100)


class MissionTemplateResponse(BaseModel):
    id: int
    name: str
    lines: list[MissionTemplateLineDto]


def to_template_line(line: MissionTemplateLineDto) -> MissionTemplateLine:
    times = {"start": parse_time(line.start), "end": parse_time(line.end)}
    return MissionTemplateLine(**{**line.model_dump(), **times})


def to_template_response(template: MissionTemplate) -> MissionTemplateResponse:
    return MissionTemplateResponse(
        id=template.id,
        name=template.name,
        lines=[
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
            for line in template.lines
        ],
    )
