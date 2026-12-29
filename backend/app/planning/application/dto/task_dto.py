import datetime

from pydantic import BaseModel, Field

from app.planning.application.dto.planning_dto import AssignRequest, Name, Note


# ── Inbound ───────────────────────────────────────────────
class TaskRequest(BaseModel):
    title: Name
    department_id: int | None = None
    due: datetime.date | None = None
    note: Note = ""


class TaskBatchRequest(BaseModel):
    """Several at once, from a template: all are created, or none."""

    tasks: list[TaskRequest] = Field(min_length=1, max_length=200)


class TaskAssigneeRequest(BaseModel):
    """None: nobody is in charge anymore."""

    assignee: AssignRequest | None = None


class TaskDoneRequest(BaseModel):
    is_done: bool


# ── Outbound ──────────────────────────────────────────────
class TaskAssigneeResponse(BaseModel):
    volunteer_id: int
    name: str
    emoji: str
    is_archived: bool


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
    occurrence_id: int


class MyTasksResponse(BaseModel):
    """The tasks the current user is in charge of, in every occurrence, by due date."""

    # Whether a volunteer is linked to the account: without one, nobody can put the user in charge.
    is_linked: bool
    tasks: list[MyTaskResponse]


class TaskListResponse(BaseModel):
    """The tasks by due date, and where the current user may add some."""

    tasks: list[TaskResponse]
    can_edit_all: bool
    editable_department_ids: list[int]
