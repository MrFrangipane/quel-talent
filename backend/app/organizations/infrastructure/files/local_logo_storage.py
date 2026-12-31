import re
from pathlib import Path

from anyio import to_thread

from app.organizations.domain.services.logos import LogoStorage

_TOKEN = re.compile(r"[A-Za-z0-9_-]+")


class LocalLogoStorage(LogoStorage):
    """Under `<upload_path>/logos/`, so that backups take them. A replaced logo is kept: emails already sent
    show it."""

    def __init__(self, upload_path: Path):
        self._root = upload_path / "logos"

    async def store(self, token: str, content: bytes) -> None:
        def write() -> None:
            self._root.mkdir(parents=True, exist_ok=True)
            (self._root / f"{token}.png").write_bytes(content)

        await to_thread.run_sync(write)

    async def delete(self, token: str) -> None:
        if _TOKEN.fullmatch(token):
            await to_thread.run_sync(lambda: (self._root / f"{token}.png").unlink(missing_ok=True))

    async def read(self, token: str) -> bytes | None:
        if not _TOKEN.fullmatch(token):
            return None
        path = self._root / f"{token}.png"
        return await to_thread.run_sync(lambda: path.read_bytes() if path.is_file() else None)
