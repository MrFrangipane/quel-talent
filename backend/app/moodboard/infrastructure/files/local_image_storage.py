import re
from pathlib import Path

from anyio import to_thread

from app.moodboard.domain.services.images import ImageSize, ImageStorage, PreparedImage

_TOKEN = re.compile(r"[A-Za-z0-9_-]+")


class LocalImageStorage(ImageStorage):
    """Under `<upload_path>/moodboard/`, so that backups take them."""

    def __init__(self, upload_path: Path):
        self._root = upload_path / "moodboard"

    def _path(self, token: str, size: ImageSize) -> Path:
        return self._root / f"{token}.{size.value}.webp"

    async def store(self, token: str, image: PreparedImage) -> None:
        def write() -> None:
            self._root.mkdir(parents=True, exist_ok=True)
            self._path(token, ImageSize.SMALL).write_bytes(image.small)
            self._path(token, ImageSize.LARGE).write_bytes(image.large)

        await to_thread.run_sync(write)

    async def read(self, token: str, size: ImageSize) -> bytes | None:
        if not _TOKEN.fullmatch(token):
            return None
        path = self._path(token, size)
        return await to_thread.run_sync(lambda: path.read_bytes() if path.is_file() else None)

    async def delete(self, token: str) -> None:
        def remove() -> None:
            for size in ImageSize:
                self._path(token, size).unlink(missing_ok=True)

        await to_thread.run_sync(remove)
