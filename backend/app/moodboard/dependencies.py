from pathlib import Path
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.events.dependencies import get_edition_repo
from app.events.domain.repositories.event_repository import EditionRepository
from app.moodboard.domain.repositories.moodboard_repository import MoodboardRepository
from app.moodboard.domain.services.board_audience import BoardAudience
from app.moodboard.domain.services.edition_directory import EditionDirectory
from app.moodboard.domain.services.images import ImagePreparer, ImageStorage
from app.moodboard.infrastructure.files.local_image_storage import LocalImageStorage
from app.moodboard.infrastructure.files.pillow_image_preparer import PillowImagePreparer
from app.moodboard.infrastructure.gateways.events_edition_directory import EventsEditionDirectory
from app.moodboard.infrastructure.live.live_board_audience import LiveBoardAudience
from app.moodboard.infrastructure.live.live_boards import LiveBoards
from app.moodboard.infrastructure.persistence.sqlalchemy_moodboard_repository import (
    SqlAlchemyMoodboardRepository,
)
from app.shared.dependencies import get_db_session

PAGE_HEADER = "X-Page"  # drawn by each page when it opens: the one a change comes from is not told about it

_live_boards = LiveBoards()


def get_live_boards() -> LiveBoards:
    return _live_boards


async def get_board_audience(
    request: Request,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    boards: Annotated[LiveBoards, Depends(get_live_boards)],
) -> BoardAudience:
    # Read by hand, like the organization: the generated API client would ask for it.
    return LiveBoardAudience(boards, session, request.headers.get(PAGE_HEADER))


async def get_moodboard_repo(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> MoodboardRepository:
    return SqlAlchemyMoodboardRepository(session)


async def get_edition_directory(
    editions: Annotated[EditionRepository, Depends(get_edition_repo)],
) -> EditionDirectory:
    return EventsEditionDirectory(editions)


def get_moodboard_image_storage() -> ImageStorage:
    return LocalImageStorage(Path(settings.upload_path))


def get_moodboard_image_preparer() -> ImagePreparer:
    return PillowImagePreparer()
