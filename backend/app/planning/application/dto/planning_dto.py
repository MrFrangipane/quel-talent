import datetime
import uuid
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints, model_validator

from app.planning.domain.models.planning import Mission, Volunteer
from app.planning.domain.services.planning_directory import Member

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
Line = Annotated[str, StringConstraints(strip_whitespace=True, max_length=255)]
Note = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]
Emoji = Annotated[str, StringConstraints(strip_whitespace=True, max_length=16)]
PeopleNeeded = Annotated[int, Field(ge=1, le=999)]
ShiftMinutes = Annotated[int, Field(ge=5, le=1440)]
# Clock time without a date nor a time zone.
ClockTime = Annotated[str, StringConstraints(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")]


# ── Inbound ───────────────────────────────────────────────
class VolunteerRequest(BaseModel):
    name: Name
    emoji: Emoji = ""
    user_id: uuid.UUID | None = None
    is_archived: bool = False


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


class MissionBatchItem(MissionRequest):
    """A mission, or a period to cut like a series."""

    every_minutes: ShiftMinutes | None = None


class MissionBatchRequest(BaseModel):
    """Several at once, from a template: all are created, or none."""

    missions: list[MissionBatchItem] = Field(min_length=1, max_length=100)


class AssignRequest(BaseModel):
    """Who to put on the mission: a volunteer, a member who may not be one yet, or a new name."""

    volunteer_id: int | None = None
    user_id: uuid.UUID | None = None
    new_name: Name | None = None

    @model_validator(mode="after")
    def _exactly_one(self) -> "AssignRequest":
        if sum(value is not None for value in (self.volunteer_id, self.user_id, self.new_name)) != 1:
            raise ValueError("Give exactly one of volunteer_id, user_id and new_name")
        return self


class AssignmentNoteRequest(BaseModel):
    note: Line = ""


# ── Outbound ──────────────────────────────────────────────
class VolunteerResponse(BaseModel):
    id: int
    name: str
    emoji: str
    user_id: uuid.UUID | None
    account_name: str
    is_archived: bool


class PlanningMemberResponse(BaseModel):
    user_id: uuid.UUID
    name: str


class VolunteerPoolResponse(BaseModel):
    """Who can be assigned: the volunteers, and the members who are not one yet."""

    volunteers: list[VolunteerResponse]
    members: list[PlanningMemberResponse]


class AssignmentResponse(BaseModel):
    volunteer_id: int
    name: str
    emoji: str
    is_archived: bool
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
    occurrence_id: int


class MyMissionsResponse(BaseModel):
    """The missions of the current user, in every occurrence."""

    # Which of the people on the missions is the user. None: no volunteer is linked to the account.
    volunteer_id: int | None
    missions: list[MyMissionResponse]


class PlanningResponse(BaseModel):
    """The missions in order, and what the current user may change."""

    missions: list[MissionResponse]
    can_edit_all: bool
    editable_department_ids: list[int]


def parse_time(value: str | None) -> datetime.time | None:
    return datetime.time.fromisoformat(value) if value else None


def format_time(value: datetime.time | None) -> str | None:
    return value.strftime("%H:%M") if value else None


def to_volunteer_response(volunteer: Volunteer, account_name: str) -> VolunteerResponse:
    return VolunteerResponse(
        id=volunteer.id,
        name=volunteer.name,
        emoji=volunteer.emoji,
        user_id=volunteer.user_id,
        account_name=account_name,
        is_archived=volunteer.is_archived,
    )


def to_member_response(member: Member) -> PlanningMemberResponse:
    return PlanningMemberResponse(user_id=member.user_id, name=member.name)


def to_mission_response(mission: Mission) -> MissionResponse:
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
                volunteer_id=assignment.volunteer.id,
                name=assignment.volunteer.name,
                emoji=assignment.volunteer.emoji,
                is_archived=assignment.volunteer.is_archived,
                note=assignment.note,
            )
            for assignment in mission.assignments
        ],
    )
