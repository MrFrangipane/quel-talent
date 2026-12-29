from app.planning.application.dto.task_template_dto import TaskTemplateResponse, to_template_response
from app.planning.domain.repositories.task_template_repository import TaskTemplateRepository


class GetTaskTemplatesQuery:
    def __init__(self, templates: TaskTemplateRepository):
        self._templates = templates

    async def execute(self) -> list[TaskTemplateResponse]:
        return [to_template_response(template) for template in await self._templates.get_all_templates()]
