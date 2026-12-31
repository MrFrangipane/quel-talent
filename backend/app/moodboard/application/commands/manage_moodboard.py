from datetime import timedelta

from app.moodboard.application.dto.moodboard_dto import (
    MoodboardFramesRequest,
    MoodboardItemResponse,
    to_item_response,
)
from app.moodboard.domain.models.moodboard_item import (
    Frame,
    ImageContent,
    MoodboardItem,
    RectangleContent,
    TextContent,
    new_image_token,
)
from app.moodboard.domain.repositories.moodboard_repository import MoodboardRepository
from app.moodboard.domain.services.board_audience import BoardAudience
from app.moodboard.domain.services.edition_directory import EditionDirectory
from app.moodboard.domain.services.images import ImagePreparer, ImageStorage
from app.shared.domain.clock import utc_now
from app.shared.domain.errors import BusinessRuleViolation, NotFound
from app.shared.domain.services.unit_of_work import UnitOfWork

# Long enough to undo a mistake: undoing only works until the page is left.
RESTORABLE_FOR = timedelta(days=1)


class AddMoodboardImageCommand:
    def __init__(
        self,
        repo: MoodboardRepository,
        editions: EditionDirectory,
        preparer: ImagePreparer,
        storage: ImageStorage,
        audience: BoardAudience,
        max_size: int,
    ):
        self._repo = repo
        self._editions = editions
        self._preparer = preparer
        self._storage = storage
        self._audience = audience
        self._max_size = max_size

    async def execute(self, edition_id: int, frame: Frame, content: bytes) -> MoodboardItemResponse:
        if not await self._editions.edition_exists(edition_id):
            raise NotFound("Edition not found")
        if not content:
            raise BusinessRuleViolation("Le fichier est vide")
        if len(content) > self._max_size:
            raise BusinessRuleViolation(
                f"Fichier trop volumineux (maximum {self._max_size // (1024 * 1024)} Mo)"
            )
        image = await self._preparer.prepare(content)
        token = new_image_token()
        await self._storage.store(token, image)
        item = MoodboardItem(edition_id=edition_id, frame=frame, content=ImageContent(token=token))
        saved = await self._repo.add_item(item)
        self._audience.items_added(edition_id, [saved])
        return to_item_response(saved)


class AddMoodboardItemCommand:
    """A rectangle or a text."""

    def __init__(self, repo: MoodboardRepository, editions: EditionDirectory, audience: BoardAudience):
        self._repo = repo
        self._audience = audience
        self._editions = editions

    async def execute(
        self, edition_id: int, frame: Frame, content: RectangleContent | TextContent
    ) -> MoodboardItemResponse:
        if not await self._editions.edition_exists(edition_id):
            raise NotFound("Edition not found")
        item = MoodboardItem(edition_id=edition_id, frame=frame, content=content)
        saved = await self._repo.add_item(item)
        self._audience.items_added(edition_id, [saved])
        return to_item_response(saved)


class ChangeMoodboardItemCommand:
    """The color of a rectangle, or the words of a text."""

    def __init__(self, repo: MoodboardRepository, audience: BoardAudience):
        self._repo = repo
        self._audience = audience

    async def execute(self, item_id: int, content: RectangleContent | TextContent) -> None:
        item = await self._repo.find_item_by_id(item_id)
        if item is None or type(item.content) is not type(content):
            raise NotFound("Moodboard item not found")
        await self._repo.save_content(item_id, content)
        self._audience.item_changed(item.edition_id, item_id, content)


class MoveMoodboardItemsCommand:
    """All or none: what was moved together stays together."""

    def __init__(self, repo: MoodboardRepository, audience: BoardAudience):
        self._repo = repo
        self._audience = audience

    async def execute(self, edition_id: int, body: MoodboardFramesRequest) -> None:
        frames = {item.id: item.to_domain() for item in body.items}
        known = {item.id for item in await self._repo.get_items(edition_id)}
        if not frames.keys() <= known:
            raise NotFound("Moodboard item not found")
        await self._repo.save_frames(frames)
        self._audience.items_moved(edition_id, frames)


class DeleteMoodboardItemsCommand:
    """All or none. They can be restored for a while; those deleted long ago are purged on the way."""

    def __init__(
        self,
        repo: MoodboardRepository,
        storage: ImageStorage,
        audience: BoardAudience,
        unit_of_work: UnitOfWork,
    ):
        self._repo = repo
        self._audience = audience
        self._storage = storage
        self._unit_of_work = unit_of_work

    async def execute(self, edition_id: int, item_ids: set[int]) -> None:
        if not item_ids <= {item.id for item in await self._repo.get_items(edition_id)}:
            raise NotFound("Moodboard item not found")
        now = utc_now()
        await self._repo.set_deleted_at(item_ids, now)
        self._audience.items_deleted(edition_id, item_ids)
        expired = await self._repo.get_items_deleted_before(now - RESTORABLE_FOR)
        await self._repo.purge_items([item.id for item in expired])
        await self._unit_of_work.commit()  # a removed file cannot be put back
        for item in expired:
            if isinstance(item.content, ImageContent):
                await self._storage.delete(item.content.token)


class RestoreMoodboardItemsCommand:
    """All or none."""

    def __init__(self, repo: MoodboardRepository, audience: BoardAudience):
        self._repo = repo
        self._audience = audience

    async def execute(self, edition_id: int, item_ids: set[int]) -> None:
        items = [item for item in await self._repo.get_items(edition_id, deleted=True) if item.id in item_ids]
        if len(items) != len(item_ids):
            raise NotFound("Moodboard item not found")
        await self._repo.set_deleted_at(item_ids, None)
        self._audience.items_added(edition_id, items)
