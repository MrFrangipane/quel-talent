from app.planning.application.dto.mission_template_dto import (
    MissionTemplateRequest,
    MissionTemplateResponse,
    to_template_line,
    to_template_response,
)
from app.planning.domain.models.mission_template import MissionTemplate
from app.planning.domain.repositories.mission_template_repository import MissionTemplateRepository
from app.planning.domain.services.planning_directory import PlanningDirectory
from app.shared.domain.errors import BusinessRuleViolation


class SaveMissionTemplateCommand:
    """Creates a template, or replaces the one with this id."""

    def __init__(self, templates: MissionTemplateRepository, directory: PlanningDirectory):
        self._templates = templates
        self._directory = directory

    async def execute(
        self, body: MissionTemplateRequest, template_id: int | None = None
    ) -> MissionTemplateResponse | None:
        if template_id is not None and await self._templates.find_template_by_id(template_id) is None:
            return None
        for department_id in {line.department_id for line in body.lines} - {None}:
            if not await self._directory.department_exists(department_id):
                raise BusinessRuleViolation("Ce pôle n'existe pas")
        lines = [to_template_line(line) for line in body.lines]
        for line in lines:
            line.check()
        template = MissionTemplate(id=template_id, name=body.name, lines=lines)
        return to_template_response(await self._templates.save_template(template))


class DeleteMissionTemplateCommand:
    def __init__(self, templates: MissionTemplateRepository):
        self._templates = templates

    async def execute(self, template_id: int) -> bool:
        if await self._templates.find_template_by_id(template_id) is None:
            return False
        await self._templates.delete_template(template_id)
        return True
