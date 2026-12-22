import logging
import re
import shutil
import tempfile
import zipfile
from decimal import Decimal
from pathlib import Path, PurePosixPath
from typing import BinaryIO

import pymupdf
from anyio import to_thread

from app.finance.infrastructure.files.local_document_storage import REPORTS_FOLDER, safe_filename
from app.legacy_import.domain.models.legacy_import import LegacyReportFile, LegacyTables, RestoredUploads
from app.legacy_import.domain.services.ports import LegacyBackupArchive
from app.legacy_import.infrastructure.pg_dump_parser import parse_pg_dump_inserts
from app.shared.domain.errors import BusinessRuleViolation
from app.shared.domain.money import to_cents

_logger = logging.getLogger(__name__)

DATABASE_MEMBER = "database.sql"
UPLOADS_MEMBER = "uploads.zip"
COMMIT_MEMBER = "git-commit.txt"

_PROOF_FOLDER = re.compile(r"[a-z]+")  # what LocalDocumentStorage serves
_REPORT_NUMBER = re.compile(r"^Note de Frais (\d+)-", re.IGNORECASE)
# "TOTAL" then, on the next line, the amount: "1 234.56 €" (the currency sign is not matched).
_REPORT_TOTAL = re.compile(r"^TOTAL[ \t]*\n[ \t]*(-?\d[\d   ]*(?:[.,]\d+)?)", re.MULTILINE)
_COPY_CHUNK = 1024 * 1024
# Root files of the legacy uploads folder that the new app keeps in its resources instead.
_IGNORED_ROOT_FILES = {"logo.png", "missing-photo.png"}


class ZipLegacyBackupArchive(LegacyBackupArchive):
    """The zip the legacy app's backup script writes:

        git-commit.txt   commit of the legacy app
        database.sql     `pg_dump --inserts` of its PostgreSQL database
        uploads.zip      its uploads folder: `<letters>/…` per proof, `generated-reports/*.pdf`

    Proof folders are restored as they are (same layout in the new app); report PDFs under the name
    the new storage serves. Anything else (legacy logo, placeholders, unsafe paths) is skipped.
    Use as a context manager: the nested uploads.zip is unpacked to a temporary file."""

    def __init__(self, file: BinaryIO, upload_root: Path):
        self._upload_root = upload_root
        self._uploads_file: BinaryIO | None = None
        try:
            self._zip = zipfile.ZipFile(file)
        except zipfile.BadZipFile as error:
            raise BusinessRuleViolation("Le fichier n'est pas une archive zip") from error
        if DATABASE_MEMBER not in self._zip.namelist():
            self._zip.close()
            raise BusinessRuleViolation(
                f"Ce n'est pas une sauvegarde de l'ancienne application : {DATABASE_MEMBER} est absent"
            )

    def __enter__(self) -> "ZipLegacyBackupArchive":
        return self

    def __exit__(self, *_: object) -> None:
        if self._uploads_file is not None:
            self._uploads_file.close()
        self._zip.close()

    # ── LegacyBackupArchive ───────────────────────────────
    async def read_tables(self) -> LegacyTables:
        return await to_thread.run_sync(self._read_tables)

    async def legacy_commit(self) -> str:
        if COMMIT_MEMBER not in self._zip.namelist():
            return ""
        return self._zip.read(COMMIT_MEMBER).decode("utf-8", errors="replace").strip()

    async def report_files(self) -> dict[int, LegacyReportFile]:
        return await to_thread.run_sync(self._report_files)

    async def restore_uploads(self) -> RestoredUploads:
        return await to_thread.run_sync(self._restore_uploads)

    # ── Blocking work (worker thread) ─────────────────────
    def _read_tables(self) -> LegacyTables:
        try:
            sql = self._zip.read(DATABASE_MEMBER).decode("utf-8")
        except UnicodeDecodeError as error:
            raise BusinessRuleViolation(f"{DATABASE_MEMBER} n'est pas encodé en UTF-8") from error
        return parse_pg_dump_inserts(sql)

    def _uploads(self) -> zipfile.ZipFile | None:
        """The nested uploads.zip, copied to a temporary file once (members of a zip inside a zip
        cannot be read without it)."""
        if UPLOADS_MEMBER not in self._zip.namelist():
            return None
        if self._uploads_file is None:
            self._uploads_file = tempfile.TemporaryFile()
            with self._zip.open(UPLOADS_MEMBER) as source:
                shutil.copyfileobj(source, self._uploads_file, _COPY_CHUNK)
        self._uploads_file.seek(0)
        try:
            return zipfile.ZipFile(self._uploads_file)
        except zipfile.BadZipFile as error:
            raise BusinessRuleViolation(f"{UPLOADS_MEMBER} n'est pas une archive zip valide") from error

    def _report_files(self) -> dict[int, LegacyReportFile]:
        uploads = self._uploads()
        if uploads is None:
            return {}
        names: dict[int, str] = {}
        with uploads:
            # Sorted: when a report was generated twice, the later file (timestamp suffix) wins.
            for name in sorted(uploads.namelist()):
                parts = PurePosixPath(name).parts
                if (
                    len(parts) == 2
                    and parts[0] == REPORTS_FOLDER
                    and (match := _REPORT_NUMBER.match(parts[1]))
                ):
                    names[int(match.group(1))] = name
            return {
                report_id: LegacyReportFile(
                    filename=safe_filename(PurePosixPath(name).name), total=_pdf_total(uploads.read(name))
                )
                for report_id, name in names.items()
            }

    def _restore_uploads(self) -> RestoredUploads:
        uploads = self._uploads()
        if uploads is None:
            return RestoredUploads(files=0, skipped=[UPLOADS_MEMBER])
        restored = 0
        skipped: list[str] = []
        with uploads:
            for member in uploads.infolist():
                if member.is_dir():
                    continue
                if member.filename in _IGNORED_ROOT_FILES:
                    continue
                target = self._target_of(member.filename)
                if target is None:
                    skipped.append(member.filename)
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                with uploads.open(member) as source, target.open("wb") as destination:
                    shutil.copyfileobj(source, destination, _COPY_CHUNK)
                restored += 1
        _logger.info("Restored %s legacy upload files (%s skipped)", restored, len(skipped))
        return RestoredUploads(files=restored, skipped=skipped)

    def _target_of(self, name: str) -> Path | None:
        """Where a member of uploads.zip goes, or None to skip it. Only `<letters>/<file>` and
        `generated-reports/<file>` are accepted, which rules out absolute paths and `..`."""
        parts = PurePosixPath(name.replace("\\", "/")).parts
        if len(parts) != 2 or parts[1].startswith("."):
            return None
        folder, filename = parts
        if folder == REPORTS_FOLDER:
            return self._upload_root / REPORTS_FOLDER / safe_filename(filename)
        if _PROOF_FOLDER.fullmatch(folder) and filename == Path(filename).name:
            return self._upload_root / folder / filename
        return None


def _pdf_total(content: bytes) -> Decimal | None:
    """The amount after "TOTAL" in a legacy expense report PDF (e.g. "1 234.56 €")."""
    try:
        with pymupdf.open(stream=content, filetype="pdf") as document:
            text = "\n".join(page.get_text() for page in document)
    except Exception:  # a damaged PDF only loses its total
        _logger.warning("Cannot read a legacy expense report PDF", exc_info=True)
        return None
    match = _REPORT_TOTAL.search(text)
    if match is None:
        return None
    return to_cents(re.sub(r"[   ]", "", match.group(1)).replace(",", "."))
