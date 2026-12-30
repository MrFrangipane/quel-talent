from app.moodboard.application.dto.moodboard_dto import MoodboardItemResponse, to_item_response
from app.moodboard.domain.repositories.moodboard_repository import MoodboardRepository


class GetMoodboardQuery:
    def __init__(self, repo: MoodboardRepository):
        self._repo = repo

    async def execute(self, edition_id: int) -> list[MoodboardItemResponse]:
        return [to_item_response(item) for item in await self._repo.get_items(edition_id)]
