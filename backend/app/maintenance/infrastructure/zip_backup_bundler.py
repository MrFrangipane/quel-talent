import asyncio
import io
import logging
import queue
import threading
import zipfile
from collections.abc import AsyncIterator
from datetime import datetime
from pathlib import Path
from typing import BinaryIO

from app.maintenance.domain.services.ports import BackupBundler

_logger = logging.getLogger(__name__)
_CHUNK_SIZE = 1024 * 1024
_DONE = object()


def write_backup_zip(output: BinaryIO, database_file: Path, database_name: str, upload_root: Path) -> int:
    """`database.sql` (or `database.sqlite`), `uploads/...` and `backup.txt`; return the file count.
    Proofs are already compressed images and PDFs: they are stored as is, only the dump is deflated."""
    count = 0
    with zipfile.ZipFile(output, "w", zipfile.ZIP_STORED, allowZip64=True) as archive:
        archive.write(database_file, database_name, compress_type=zipfile.ZIP_DEFLATED)
        if upload_root.is_dir():
            for path in sorted(upload_root.rglob("*")):
                if path.is_file():
                    archive.write(path, f"uploads/{path.relative_to(upload_root).as_posix()}")
                    count += 1
        archive.writestr("backup.txt", f"created_at={datetime.now().isoformat()}\nfiles={count}\n")
    return count


class _Cancelled(Exception):
    pass


class _QueueWriter(io.RawIOBase):
    """Unseekable file object handing ~1 MB chunks to the response (zipfile supports those)."""

    def __init__(self, chunks: queue.Queue, cancelled: threading.Event):
        self._chunks = chunks
        self._cancelled = cancelled
        self._buffer = bytearray()

    def writable(self) -> bool:
        return True

    def write(self, data) -> int:
        self._buffer += data
        if len(self._buffer) >= _CHUNK_SIZE:
            self.drain()
        return len(data)

    def drain(self) -> None:
        if self._buffer:
            self.put(bytes(self._buffer))
            self._buffer.clear()

    def put(self, item) -> None:
        # Bounded queue: the zip is produced at the pace of the download. Gives up when it stops.
        while True:
            if self._cancelled.is_set():
                raise _Cancelled
            try:
                self._chunks.put(item, timeout=1)
                return
            except queue.Full:
                continue


class ZipBackupBundler(BackupBundler):
    def __init__(self, upload_root: Path):
        self.upload_root = upload_root

    async def stream(self, database_file: Path, database_name: str) -> AsyncIterator[bytes]:
        chunks: queue.Queue = queue.Queue(maxsize=8)
        cancelled = threading.Event()
        writer = _QueueWriter(chunks, cancelled)

        def produce() -> None:
            try:
                write_backup_zip(writer, database_file, database_name, self.upload_root)
                writer.drain()
                writer.put(_DONE)
            except _Cancelled:
                pass
            except Exception as error:  # reported to the consumer, which aborts the download
                try:
                    writer.put(error)
                except _Cancelled:
                    pass

        producer = asyncio.create_task(asyncio.to_thread(produce))
        try:
            while True:
                item = await asyncio.to_thread(chunks.get)
                if item is _DONE:
                    break
                if isinstance(item, Exception):
                    _logger.error("Backup download aborted", exc_info=item)
                    raise item
                yield item
        finally:
            cancelled.set()
            await producer
