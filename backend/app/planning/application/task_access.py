import uuid

from app.planning.application.dto.task_dto import TaskAssigneeResponse, TaskResponse
from app.planning.application.planning_rights import planning_editor
from app.planning.domain.models.planning import PlanningEditor
from app.planning.domain.models.task import Task
from app.planning.domain.services.planning_directory import PlanningDirectory


class TaskAccess:
    """What someone may do with the tasks of an occurrence, and how these are shown to them: same rights as on
    the missions, and whoever is in charge of a task may also tick it."""

    def __init__(self, user_id: uuid.UUID, editor: PlanningEditor, user_names: dict[uuid.UUID, str]):
        self._user_id = user_id
        self._user_names = user_names
        self.editor = editor

    @classmethod
    async def of(
        cls, directory: PlanningDirectory, user_id: uuid.UUID, manages_planning: bool, occurrence_id: int
    ) -> "TaskAccess":
        editor = await planning_editor(directory, user_id, manages_planning, occurrence_id)
        return cls(user_id, editor, await directory.get_user_names())

    def check_can_tick(self, task: Task) -> None:
        if not task.is_assigned_to(self._user_id):
            self.editor.check_can_edit(task.department_id)

    def to_response(self, task: Task) -> TaskResponse:
        can_edit = self.editor.can_edit(task.department_id)
        assignee = task.assignee
        return TaskResponse(
            id=task.id,
            title=task.title,
            department_id=task.department_id,
            assignee=assignee
            and TaskAssigneeResponse(
                volunteer_id=assignee.id,
                name=assignee.name,
                emoji=assignee.emoji,
                is_archived=assignee.is_archived,
            ),
            due=task.due,
            note=task.note,
            done_at=task.done_at,
            done_by=self._user_names.get(task.done_by_user_id, ""),
            can_edit=can_edit,
            can_tick=can_edit or task.is_assigned_to(self._user_id),
        )
