import re
from pathlib import Path

from anyio import to_thread

from app.media.domain.services.ports import MediaStorage

MEDIA_FOLDER = "media"
_TOKEN = re.compile(r"[A-Za-z0-9_-]+")


class LocalMediaStorage(MediaStorage):
    """One file per token under `<upload_path>/media/`, so that backups take them with the proofs."""

    def __init__(self, upload_path: Path):
        self._root = upload_path / MEDIA_FOLDER

    def _path(self, token: str) -> Path:
        if not _TOKEN.fullmatch(token):
            raise ValueError("Invalid media token")
        return self._root / token

    async def store(self, token: str, content: bytes) -> None:
        def write() -> None:
            self._root.mkdir(parents=True, exist_ok=True)
            self._path(token).write_bytes(content)

        await to_thread.run_sync(write)

    async def read(self, token: str) -> bytes | None:
        path = self._path(token)
        return await to_thread.run_sync(lambda: path.read_bytes() if path.is_file() else None)

    async def delete(self, token: str) -> None:
        self._path(token).unlink(missing_ok=True)
