import uuid

from app.planning.application.assignees import find_assignee
from app.planning.application.dto.task_dto import (
    TaskAssigneeRequest,
    TaskDoneRequest,
    TaskRequest,
    TaskResponse,
)
from app.planning.application.task_access import TaskAccess
from app.planning.domain.models.task import Task
from app.planning.domain.repositories.planning_repository import VolunteerRepository
from app.planning.domain.repositories.task_repository import TaskRepository
from app.planning.domain.services.planning_directory import PlanningDirectory
from app.shared.domain.errors import BusinessRuleViolation, NotFound


class _TaskCommand:
    """`user_id` and `manages_planning` say who is asking: a department chief only edits their own."""

    def __init__(
        self,
        tasks: TaskRepository,
        directory: PlanningDirectory,
        user_id: uuid.UUID,
        manages_planning: bool,
    ):
        self._tasks = tasks
        self._directory = directory
        self._user_id = user_id
        self._manages_planning = manages_planning

    async def _access(self, edition_id: int) -> TaskAccess:
        return await TaskAccess.of(self._directory, self._user_id, self._manages_planning, edition_id)

    async def _fill(self, task: Task, body: TaskRequest) -> None:
        if body.department_id is not None and not await self._directory.department_exists(body.department_id):
            raise BusinessRuleViolation("Ce pôle n'existe pas")
        task.title = body.title
        task.department_id = body.department_id
        task.due = body.due
        task.note = body.note


class CreateTasksCommand(_TaskCommand):
    async def execute(self, edition_id: int, items: list[TaskRequest]) -> list[TaskResponse]:
        if not await self._directory.edition_exists(edition_id):
            raise NotFound("Edition not found")
        access = await self._access(edition_id)
        for item in items:
            access.editor.check_can_edit(item.department_id)
        created = []
        for item in items:
            task = Task(edition_id=edition_id, title=item.title)
            await self._fill(task, item)
            created.append(access.to_response(await self._tasks.save_task(task)))
        return created


class UpdateTaskCommand(_TaskCommand):
    async def execute(self, task_id: int, body: TaskRequest) -> TaskResponse:
        task = await self._tasks.find_task_by_id(task_id)
        if task is None:
            raise NotFound("Task not found")
        access = await self._access(task.edition_id)
        access.editor.check_can_edit(task.department_id)
        access.editor.check_can_edit(body.department_id)  # nor give it to a department they do not lead
        await self._fill(task, body)
        return access.to_response(await self._tasks.save_task(task))


class DeleteTaskCommand(_TaskCommand):
    async def execute(self, task_id: int) -> None:
        task = await self._tasks.find_task_by_id(task_id)
        if task is None:
            raise NotFound("Task not found")
        (await self._access(task.edition_id)).editor.check_can_edit(task.department_id)
        await self._tasks.delete_task(task_id)


class SetTaskAssigneeCommand(_TaskCommand):
    def __init__(
        self,
        tasks: TaskRepository,
        volunteers: VolunteerRepository,
        directory: PlanningDirectory,
        user_id: uuid.UUID,
        manages_planning: bool,
    ):
        super().__init__(tasks, directory, user_id, manages_planning)
        self._volunteers = volunteers

    async def execute(self, task_id: int, body: TaskAssigneeRequest) -> TaskResponse:
        task = await self._tasks.find_task_by_id(task_id)
        if task is None:
            raise NotFound("Task not found")
        access = await self._access(task.edition_id)
        access.editor.check_can_edit(task.department_id)
        task.assignee = (
            await find_assignee(self._volunteers, self._directory, body.assignee) if body.assignee else None
        )
        return access.to_response(await self._tasks.save_task(task))


class SetTaskDoneCommand(_TaskCommand):
    async def execute(self, task_id: int, body: TaskDoneRequest) -> TaskResponse:
        task = await self._tasks.find_task_by_id(task_id)
        if task is None:
            raise NotFound("Task not found")
        access = await self._access(task.edition_id)
        access.check_can_tick(task)
        task.set_done(body.is_done, self._user_id)
        return access.to_response(await self._tasks.save_task(task))
