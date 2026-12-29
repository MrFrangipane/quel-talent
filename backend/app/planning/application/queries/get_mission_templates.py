from app.planning.application.dto.mission_template_dto import MissionTemplateResponse, to_template_response
from app.planning.domain.repositories.mission_template_repository import MissionTemplateRepository


class GetMissionTemplatesQuery:
    def __init__(self, templates: MissionTemplateRepository):
        self._templates = templates

    async def execute(self) -> list[MissionTemplateResponse]:
        return [to_template_response(template) for template in await self._templates.get_all_templates()]
