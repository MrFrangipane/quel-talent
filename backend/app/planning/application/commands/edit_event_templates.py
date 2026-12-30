from app.planning.application.dto.event_template_dto import (
    EventTemplateRequest,
    EventTemplateResponse,
    to_mission_line,
    to_template_response,
)
from app.planning.domain.models.event_template import EventTemplate, TaskTemplateLine
from app.planning.domain.repositories.event_template_repository import EventTemplateRepository
from app.planning.domain.services.planning_directory import PlanningDirectory
from app.shared.domain.errors import BusinessRuleViolation, NotFound


class SaveEventTemplateCommand:
    """Creates a template, or replaces the one with this id."""

    def __init__(self, templates: EventTemplateRepository, directory: PlanningDirectory):
        self._templates = templates
        self._directory = directory

    async def execute(
        self, body: EventTemplateRequest, template_id: int | None = None
    ) -> EventTemplateResponse:
        if template_id is not None and await self._templates.find_template_by_id(template_id) is None:
            raise NotFound("Event template not found")
        for department_id in {line.department_id for line in [*body.tasks, *body.missions]} - {None}:
            if not await self._directory.department_exists(department_id):
                raise BusinessRuleViolation("Ce pôle n'existe pas")
        missions = [to_mission_line(line) for line in body.missions]
        for mission in missions:
            mission.check()
        tasks = [TaskTemplateLine(**line.model_dump()) for line in body.tasks]
        template = EventTemplate(id=template_id, name=body.name, tasks=tasks, missions=missions)
        template.sort_tasks()
        return to_template_response(await self._templates.save_template(template))


class DeleteEventTemplateCommand:
    def __init__(self, templates: EventTemplateRepository):
        self._templates = templates

    async def execute(self, template_id: int) -> None:
        if await self._templates.find_template_by_id(template_id) is None:
            raise NotFound("Event template not found")
        await self._templates.delete_template(template_id)
