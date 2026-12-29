import uuid

from app.planning.application.dto.task_dto import TaskListResponse
from app.planning.application.task_access import TaskAccess
from app.planning.domain.repositories.task_repository import TaskRepository
from app.planning.domain.services.planning_directory import PlanningDirectory


class GetTasksQuery:
    def __init__(self, tasks: TaskRepository, directory: PlanningDirectory):
        self._tasks = tasks
        self._directory = directory

    async def execute(
        self, occurrence_id: int, user_id: uuid.UUID, manages_planning: bool
    ) -> TaskListResponse | None:
        if not await self._directory.occurrence_exists(occurrence_id):
            return None
        access = await TaskAccess.of(self._directory, user_id, manages_planning, occurrence_id)
        tasks = await self._tasks.get_all_tasks(occurrence_id)
        return TaskListResponse(
            tasks=[access.to_response(task) for task in sorted(tasks, key=lambda t: t.order)],
            can_edit_all=access.editor.edits_all,
            editable_department_ids=sorted(access.editor.department_ids),
        )
