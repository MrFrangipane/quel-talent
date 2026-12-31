import datetime
import uuid
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from app.planning.domain.models.planning import Mission
from app.planning.domain.services.planning_directory import Member

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
Line = Annotated[str, StringConstraints(strip_whitespace=True, max_length=255)]
Note = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]
PeopleNeeded = Annotated[int, Field(ge=1, le=999)]
ShiftMinutes = Annotated[int, Field(ge=5, le=1440)]
# Clock time without a date nor a time zone.
ClockTime = Annotated[str, StringConstraints(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")]


# ── Inbound ───────────────────────────────────────────────
class MissionRequest(BaseModel):
    title: Name
    department_id: int | None = None
    day: datetime.date | None = None
    start: ClockTime | None = None
    end: ClockTime | None = None
    place: Line = ""
    people_needed: PeopleNeeded | None = None
    note: Note = ""


class MissionSeriesRequest(MissionRequest):
    """The period from `start` to `end`, cut into missions of `every_minutes`."""

    every_minutes: ShiftMinutes


class MissionPlanRequest(MissionRequest):
    """A mission, or a period to cut like a series."""

    every_minutes: ShiftMinutes | None = None


class AssignRequest(BaseModel):
    """The member to put on the mission."""

    user_id: uuid.UUID


class AssignmentNoteRequest(BaseModel):
    note: Line = ""


# ── Outbound ──────────────────────────────────────────────
class PlanningMemberResponse(BaseModel):
    """Someone who can be put on a mission or a task."""

    user_id: uuid.UUID
    name: str


class AssignmentResponse(BaseModel):
    user_id: uuid.UUID
    name: str
    note: str


class MissionResponse(BaseModel):
    id: int
    title: str
    department_id: int | None
    day: datetime.date | None
    start: str | None
    end: str | None
    place: str
    people_needed: int | None
    note: str
    assignments: list[AssignmentResponse]


class MyMissionResponse(MissionResponse):
    edition_id: int


class MyMissionsResponse(BaseModel):
    """The missions of the current user, in every edition."""

    missions: list[MyMissionResponse]


class TodoCountResponse(BaseModel):
    """What the current user has to do in one of their organizations."""

    slug: str
    count: int


class PlanningResponse(BaseModel):
    """The missions in order, and what the current user may change."""

    missions: list[MissionResponse]
    can_edit_all: bool
    editable_department_ids: list[int]


def parse_time(value: str | None) -> datetime.time | None:
    return datetime.time.fromisoformat(value) if value else None


def format_time(value: datetime.time | None) -> str | None:
    return value.strftime("%H:%M") if value else None


def person_name(user_names: dict[uuid.UUID, str], user_id: uuid.UUID) -> str:
    return user_names.get(user_id) or "Compte sans nom"


def to_member_response(member: Member) -> PlanningMemberResponse:
    return PlanningMemberResponse(user_id=member.user_id, name=member.name)


def to_mission_response(mission: Mission, user_names: dict[uuid.UUID, str]) -> MissionResponse:
    return MissionResponse(
        id=mission.id,
        title=mission.title,
        department_id=mission.department_id,
        day=mission.day,
        start=format_time(mission.start),
        end=format_time(mission.end),
        place=mission.place,
        people_needed=mission.people_needed,
        note=mission.note,
        assignments=[
            AssignmentResponse(
                user_id=assignment.user_id,
                name=person_name(user_names, assignment.user_id),
                note=assignment.note,
            )
            for assignment in mission.assignments
        ],
    )
