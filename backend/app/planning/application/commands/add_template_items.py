import uuid

from app.planning.application.commands.edit_missions import CreateMissionsCommand
from app.planning.application.commands.edit_tasks import CreateTasksCommand
from app.planning.application.dto.event_template_dto import TemplateItemsRequest, TemplateItemsResponse
from app.planning.domain.repositories.planning_repository import MissionRepository
from app.planning.domain.repositories.task_repository import TaskRepository
from app.planning.domain.services.planning_directory import PlanningDirectory


class AddTemplateItemsCommand:
    """Adds the tasks and missions of a template to an edition, all or nothing: they share the request's
    transaction, so a mission that is refused takes the tasks back too."""

    def __init__(
        self,
        tasks: TaskRepository,
        missions: MissionRepository,
        directory: PlanningDirectory,
        user_id: uuid.UUID,
        manages_planning: bool,
    ):
        self._create_tasks = CreateTasksCommand(tasks, directory, user_id, manages_planning)
        self._create_missions = CreateMissionsCommand(missions, directory, user_id, manages_planning)

    async def execute(self, edition_id: int, body: TemplateItemsRequest) -> TemplateItemsResponse:
        return TemplateItemsResponse(
            tasks=await self._create_tasks.execute(edition_id, body.tasks),
            missions=await self._create_missions.execute(edition_id, body.missions),
        )
