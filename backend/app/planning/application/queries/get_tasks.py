import uuid

from app.planning.application.dto.task_dto import MyTaskResponse, MyTasksResponse, TaskListResponse
from app.planning.application.task_access import TaskAccess
from app.planning.domain.repositories.planning_repository import VolunteerRepository
from app.planning.domain.repositories.task_repository import TaskRepository
from app.planning.domain.services.planning_directory import PlanningDirectory
from app.shared.domain.errors import NotFound


class GetTasksQuery:
    def __init__(self, tasks: TaskRepository, directory: PlanningDirectory):
        self._tasks = tasks
        self._directory = directory

    async def execute(self, edition_id: int, user_id: uuid.UUID, manages_planning: bool) -> TaskListResponse:
        if not await self._directory.edition_exists(edition_id):
            raise NotFound("Edition not found")
        access = await TaskAccess.of(self._directory, user_id, manages_planning, edition_id)
        tasks = await self._tasks.get_all_tasks(edition_id)
        return TaskListResponse(
            tasks=[access.to_response(task) for task in sorted(tasks, key=lambda t: t.order)],
            can_edit_all=access.editor.edits_all,
            editable_department_ids=sorted(access.editor.department_ids),
        )


class GetMyTasksQuery:
    def __init__(self, tasks: TaskRepository, volunteers: VolunteerRepository, directory: PlanningDirectory):
        self._tasks = tasks
        self._volunteers = volunteers
        self._directory = directory

    async def execute(self, user_id: uuid.UUID, manages_planning: bool) -> MyTasksResponse:
        volunteer = await self._volunteers.find_volunteer_by_user(user_id)
        if volunteer is None:
            return MyTasksResponse(is_linked=False, tasks=[])
        existing = await self._directory.get_edition_ids()
        tasks = [t for t in await self._tasks.get_tasks_of(volunteer.id) if t.edition_id in existing]
        access = {
            edition_id: await TaskAccess.of(self._directory, user_id, manages_planning, edition_id)
            for edition_id in {t.edition_id for t in tasks}
        }
        return MyTasksResponse(
            is_linked=True,
            tasks=[
                MyTaskResponse(
                    **access[task.edition_id].to_response(task).model_dump(),
                    edition_id=task.edition_id,
                )
                for task in sorted(tasks, key=lambda t: t.order)
            ],
        )
