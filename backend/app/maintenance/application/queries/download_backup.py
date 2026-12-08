import tempfile
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from app.maintenance.domain.services.ports import BackupBundler, DatabaseDumper


@dataclass(frozen=True)
class BackupDownload:
    filename: str
    chunks: AsyncIterator[bytes]


class DownloadBackupQuery:
    """Dumps the database first (a failure is still reported as an error), then streams the bundle."""

    def __init__(self, dumper: DatabaseDumper, bundler: BackupBundler):
        self.dumper = dumper
        self.bundler = bundler

    async def execute(self) -> BackupDownload:
        with tempfile.NamedTemporaryFile(prefix="quel-talent-db-", delete=False) as file:
            dump = Path(file.name)
        try:
            database_name = await self.dumper.dump(dump)
        except BaseException:
            dump.unlink(missing_ok=True)
            raise
        filename = f"quel-talent-backup-{datetime.now():%Y-%m-%d-%H%M}.zip"
        return BackupDownload(filename, self._chunks(dump, database_name))

    async def _chunks(self, dump: Path, database_name: str) -> AsyncIterator[bytes]:
        try:
            async for chunk in self.bundler.stream(dump, database_name):
                yield chunk
        finally:
            dump.unlink(missing_ok=True)
