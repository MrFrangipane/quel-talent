import datetime
import uuid

from pydantic import BaseModel

from app.planning.application.dto.planning_dto import Name, Note


# ── Inbound ───────────────────────────────────────────────
class TaskRequest(BaseModel):
    title: Name
    department_id: int | None = None
    due: datetime.date | None = None
    note: Note = ""


class TaskAssigneeRequest(BaseModel):
    """None: nobody is in charge anymore."""

    user_id: uuid.UUID | None = None


class TaskDoneRequest(BaseModel):
    is_done: bool


# ── Outbound ──────────────────────────────────────────────
class TaskAssigneeResponse(BaseModel):
    user_id: uuid.UUID
    name: str


class TaskResponse(BaseModel):
    id: int
    title: str
    department_id: int | None
    assignee: TaskAssigneeResponse | None
    due: datetime.date | None
    note: str
    done_at: datetime.datetime | None
    done_by: str
    # What the current user may do with it.
    can_edit: bool
    can_tick: bool


class MyTaskResponse(TaskResponse):
    edition_id: int


class MyTasksResponse(BaseModel):
    """The tasks the current user is in charge of, in every edition, by due date."""

    tasks: list[MyTaskResponse]


class TaskListResponse(BaseModel):
    """The tasks by due date, and where the current user may add some."""

    tasks: list[TaskResponse]
    can_edit_all: bool
    editable_department_ids: list[int]
