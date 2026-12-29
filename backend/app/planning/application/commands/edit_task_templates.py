from app.planning.application.dto.task_template_dto import (
    TaskTemplateRequest,
    TaskTemplateResponse,
    to_template_response,
)
from app.planning.domain.models.task_template import TaskTemplate, TaskTemplateLine
from app.planning.domain.repositories.task_template_repository import TaskTemplateRepository
from app.planning.domain.services.planning_directory import PlanningDirectory
from app.shared.domain.errors import BusinessRuleViolation


class SaveTaskTemplateCommand:
    """Creates a template, or replaces the one with this id."""

    def __init__(self, templates: TaskTemplateRepository, directory: PlanningDirectory):
        self._templates = templates
        self._directory = directory

    async def execute(
        self, body: TaskTemplateRequest, template_id: int | None = None
    ) -> TaskTemplateResponse | None:
        if template_id is not None and await self._templates.find_template_by_id(template_id) is None:
            return None
        for department_id in {line.department_id for line in body.lines} - {None}:
            if not await self._directory.department_exists(department_id):
                raise BusinessRuleViolation("Ce pôle n'existe pas")
        lines = [TaskTemplateLine(**line.model_dump()) for line in body.lines]
        template = TaskTemplate(id=template_id, name=body.name, lines=lines)
        template.sort_lines()
        return to_template_response(await self._templates.save_template(template))


class DeleteTaskTemplateCommand:
    def __init__(self, templates: TaskTemplateRepository):
        self._templates = templates

    async def execute(self, template_id: int) -> bool:
        if await self._templates.find_template_by_id(template_id) is None:
            return False
        await self._templates.delete_template(template_id)
        return True
