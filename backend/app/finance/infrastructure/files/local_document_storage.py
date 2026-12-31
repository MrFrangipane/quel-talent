import json
import logging
import re
import secrets
import shutil
import string
from datetime import datetime
from pathlib import Path

import pymupdf
from anyio import to_thread
from PIL import Image

from app.finance.domain.models.proof import StoredFile
from app.finance.domain.services.document_storage import DocumentStorage
from app.shared.domain.errors import BusinessRuleViolation

_logger = logging.getLogger(__name__)

THUMBNAIL_SIZE = 300
FULL_RESOLUTION_SIZE = 2000
REPORTS_FOLDER = "generated-reports"
_PAGE_FILENAME = re.compile(r"page\d+s?\.jpg", re.IGNORECASE)


def _page_filename(page: int, thumbnail: bool) -> str:
    return f"page{page:03}s.jpg" if thumbnail else f"page{page:03}.jpg"


def safe_filename(filename: str) -> str:
    name = Path(filename).name
    return re.sub(r"[^\w.\- ]", "_", name) or "upload"


class LocalDocumentStorage(DocumentStorage):
    """Stores uploads under `<upload_path>/<8 random letters>/` (same layout as the legacy app):
    the original file, `pageNNN.jpg` (2000px), `pageNNNs.jpg` (300px thumbnail) and `metadata.json`."""

    def __init__(self, upload_path: Path, resources_path: Path):
        self._root = upload_path
        self._resources = resources_path

    # ── Proofs ────────────────────────────────────────────
    async def store_proof(self, original_filename: str, content: bytes) -> StoredFile:
        return await to_thread.run_sync(self._store_proof_blocking, original_filename, content)

    def _store_proof_blocking(self, original_filename: str, content: bytes) -> StoredFile:
        folder_name = "".join(secrets.choice(string.ascii_lowercase) for _ in range(8))
        folder = self._root / folder_name
        folder.mkdir(parents=True, exist_ok=False)
        filename = safe_filename(original_filename)
        if _PAGE_FILENAME.fullmatch(filename):  # the converted pages would overwrite it
            filename = f"original-{filename}"
        source = folder / filename
        source.write_bytes(content)

        try:
            if source.suffix.lower() == ".pdf":
                page_count = self._pdf_to_images(source, folder)
            else:
                page_count = 1
                self._image_to_jpeg(source, folder / _page_filename(0, True), THUMBNAIL_SIZE)
                self._image_to_jpeg(source, folder / _page_filename(0, False), FULL_RESOLUTION_SIZE)
        except Exception as error:
            _logger.exception("Cannot convert upload %s", filename)
            shutil.rmtree(folder, ignore_errors=True)
            raise BusinessRuleViolation(f"Impossible de lire le fichier : {error}") from error

        (folder / "metadata.json").write_text(
            json.dumps(
                {
                    "page_count": page_count,
                    "original_filename": filename,
                    "upload_date": datetime.now().isoformat(),
                }
            )
        )
        return StoredFile(folder=folder_name, filename=filename, page_count=page_count)

    @staticmethod
    def _pdf_to_images(source: Path, folder: Path) -> int:
        # From memory: given a path, PyMuPDF keeps a broken file open, and Windows then refuses to delete it.
        with pymupdf.open(stream=source.read_bytes(), filetype="pdf") as document:
            for number in range(document.page_count):
                page = document.load_page(number)
                longest_side_points = max(page.rect.width, page.rect.height)
                for size, thumbnail in ((FULL_RESOLUTION_SIZE, False), (THUMBNAIL_SIZE, True)):
                    dpi = max(int(size * 72 / longest_side_points), 10)
                    page.get_pixmap(dpi=dpi).save(
                        str(folder / _page_filename(number, thumbnail)), jpg_quality=75
                    )
            return document.page_count

    @staticmethod
    def _image_to_jpeg(source: Path, target: Path, size: int) -> None:
        with Image.open(source) as image:
            image.thumbnail((size, size))
            if image.mode != "RGB":
                image = image.convert("RGB")
            image.save(target, format="JPEG")

    async def read_proof_page(self, file: StoredFile, page: int, thumbnail: bool) -> bytes | None:
        if page < 0 or page >= file.page_count or not re.fullmatch(r"[a-z]+", file.folder):
            return None
        path = self._root / file.folder / _page_filename(page, thumbnail)
        return path.read_bytes() if path.is_file() else None

    async def read_proof_original(self, file: StoredFile) -> bytes | None:
        if not re.fullmatch(r"[a-z]+", file.folder):
            return None
        path = self._root / file.folder / safe_filename(file.filename)
        return path.read_bytes() if path.is_file() else None

    async def delete_proof(self, folder: str) -> None:
        # Exactly the names given above: never one of the other folders kept next to them (media, logos...).
        if re.fullmatch(r"[a-z]{8}", folder):
            await to_thread.run_sync(lambda: shutil.rmtree(self._root / folder, ignore_errors=True))

    async def missing_page_placeholder(self) -> bytes:
        return (self._resources / "images" / "missing-photo.png").read_bytes()

    # ── Reports ───────────────────────────────────────────
    async def store_report(self, filename: str, content: bytes) -> None:
        folder = self._root / REPORTS_FOLDER
        folder.mkdir(parents=True, exist_ok=True)
        (folder / safe_filename(filename)).write_bytes(content)

    async def delete_report(self, filename: str) -> None:
        (self._root / REPORTS_FOLDER / safe_filename(filename)).unlink(missing_ok=True)

    async def read_report(self, filename: str) -> bytes | None:
        path = self._root / REPORTS_FOLDER / safe_filename(filename)
        return path.read_bytes() if filename and path.is_file() else None
