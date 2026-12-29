from app.planning.application.dto.event_template_dto import EventTemplateResponse, to_template_response
from app.planning.domain.repositories.event_template_repository import EventTemplateRepository


class GetEventTemplatesQuery:
    def __init__(self, templates: EventTemplateRepository):
        self._templates = templates

    async def execute(self) -> list[EventTemplateResponse]:
        return [to_template_response(template) for template in await self._templates.get_all_templates()]
