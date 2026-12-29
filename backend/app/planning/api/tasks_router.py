from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.identity.dependencies import require_permission
from app.identity.domain.models.permission import Permission
from app.identity.domain.models.user import User
from app.planning.application.commands.edit_tasks import (
    CreateTasksCommand,
    DeleteTaskCommand,
    SetTaskAssigneeCommand,
    SetTaskDoneCommand,
    UpdateTaskCommand,
)
from app.planning.application.dto.task_dto import (
    MyTasksResponse,
    TaskAssigneeRequest,
    TaskBatchRequest,
    TaskDoneRequest,
    TaskListResponse,
    TaskRequest,
    TaskResponse,
)
from app.planning.application.queries.get_tasks import GetMyTasksQuery, GetTasksQuery
from app.planning.dependencies import get_planning_directory, get_task_repo, get_volunteer_repo
from app.planning.domain.repositories.planning_repository import VolunteerRepository
from app.planning.domain.repositories.task_repository import TaskRepository
from app.planning.domain.services.planning_directory import PlanningDirectory

tasks_router = APIRouter()

_OCCURRENCE_NOT_FOUND = HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Occurrence not found")
_TASK_NOT_FOUND = HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

# As for the missions, this guard is only the first check: who may change a task depends on its department and
# on who is in charge, so the commands decide.
Reader = Annotated[User, Depends(require_permission(Permission.READ_EVENTS))]
Tasks = Annotated[TaskRepository, Depends(get_task_repo)]
Volunteers = Annotated[VolunteerRepository, Depends(get_volunteer_repo)]
Directory = Annotated[PlanningDirectory, Depends(get_planning_directory)]


def _manages(user: User) -> bool:
    return user.can(Permission.MANAGE_PLANNING)


@tasks_router.get("/my-tasks", response_model=MyTasksResponse, operation_id="get_my_tasks")
async def get_my_tasks(user: Reader, tasks: Tasks, volunteers: Volunteers, directory: Directory):
    return await GetMyTasksQuery(tasks, volunteers, directory).execute(user.id, _manages(user))


@tasks_router.get(
    "/occurrences/{occurrence_id}/tasks", response_model=TaskListResponse, operation_id="get_tasks"
)
async def get_tasks(occurrence_id: int, user: Reader, tasks: Tasks, directory: Directory):
    result = await GetTasksQuery(tasks, directory).execute(occurrence_id, user.id, _manages(user))
    if result is None:
        raise _OCCURRENCE_NOT_FOUND
    return result


@tasks_router.post(
    "/occurrences/{occurrence_id}/tasks",
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="create_task",
)
async def create_task(
    occurrence_id: int, body: TaskRequest, user: Reader, tasks: Tasks, directory: Directory
):
    command = CreateTasksCommand(tasks, directory, user.id, _manages(user))
    result = await command.execute(occurrence_id, TaskBatchRequest(tasks=[body]))
    if result is None:
        raise _OCCURRENCE_NOT_FOUND
    return result[0]


@tasks_router.post(
    "/occurrences/{occurrence_id}/tasks/batch",
    response_model=list[TaskResponse],
    status_code=status.HTTP_201_CREATED,
    operation_id="create_tasks",
)
async def create_tasks(
    occurrence_id: int, body: TaskBatchRequest, user: Reader, tasks: Tasks, directory: Directory
):
    command = CreateTasksCommand(tasks, directory, user.id, _manages(user))
    result = await command.execute(occurrence_id, body)
    if result is None:
        raise _OCCURRENCE_NOT_FOUND
    return result


@tasks_router.put("/tasks/{task_id}", response_model=TaskResponse, operation_id="update_task")
async def update_task(task_id: int, body: TaskRequest, user: Reader, tasks: Tasks, directory: Directory):
    result = await UpdateTaskCommand(tasks, directory, user.id, _manages(user)).execute(task_id, body)
    if result is None:
        raise _TASK_NOT_FOUND
    return result


@tasks_router.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT, operation_id="delete_task")
async def delete_task(task_id: int, user: Reader, tasks: Tasks, directory: Directory) -> None:
    if not await DeleteTaskCommand(tasks, directory, user.id, _manages(user)).execute(task_id):
        raise _TASK_NOT_FOUND


@tasks_router.put("/tasks/{task_id}/assignee", response_model=TaskResponse, operation_id="set_task_assignee")
async def set_task_assignee(
    task_id: int,
    body: TaskAssigneeRequest,
    user: Reader,
    tasks: Tasks,
    volunteers: Volunteers,
    directory: Directory,
):
    command = SetTaskAssigneeCommand(tasks, volunteers, directory, user.id, _manages(user))
    result = await command.execute(task_id, body)
    if result is None:
        raise _TASK_NOT_FOUND
    return result


@tasks_router.put("/tasks/{task_id}/done", response_model=TaskResponse, operation_id="set_task_done")
async def set_task_done(
    task_id: int, body: TaskDoneRequest, user: Reader, tasks: Tasks, directory: Directory
):
    result = await SetTaskDoneCommand(tasks, directory, user.id, _manages(user)).execute(task_id, body)
    if result is None:
        raise _TASK_NOT_FOUND
    return result
