"""Console scripts declared in pyproject.toml (`uv run migrate`, ...)."""

import asyncio
import logging
import subprocess
import sys
import zipfile
from datetime import datetime
from pathlib import Path

from alembic.config import Config

from alembic import command

BACKEND_ROOT = Path(__file__).resolve().parent.parent
_logger = logging.getLogger("scripts")


def _alembic_config() -> Config:
    return Config(str(BACKEND_ROOT / "alembic.ini"))


def migrate() -> None:
    """Upgrade the database to the latest revision."""
    command.upgrade(_alembic_config(), "head")


def migrate_down() -> None:
    """Downgrade one revision (or to the revision given as argument)."""
    command.downgrade(_alembic_config(), sys.argv[1] if len(sys.argv) > 1 else "-1")


def migrate_create() -> None:
    """Autogenerate a revision: `uv run migrate-create "message"`. Rename the file to the next 000N id."""
    if len(sys.argv) < 2:
        raise SystemExit('usage: migrate-create "message"')
    versions = BACKEND_ROOT / "alembic" / "versions"
    next_id = f"{len(list(versions.glob('[0-9][0-9][0-9][0-9]_*.py'))) + 1:04d}"
    command.revision(_alembic_config(), message=sys.argv[1], autogenerate=True, rev_id=next_id)


def backup() -> None:
    """Zip a database dump (Postgres via pg_dump, or the SQLite file) and the uploads folder:
    `uv run backup output.zip`."""
    from app.config import settings

    logging.basicConfig(level=logging.INFO)
    if len(sys.argv) < 2:
        raise SystemExit("usage: backup <output.zip>")
    output = Path(sys.argv[1])
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        url = settings.database_url
        if url.startswith("postgresql"):
            dump = subprocess.run(
                ["pg_dump", "--no-owner", url.replace("+asyncpg", "")], check=True, capture_output=True
            ).stdout
            archive.writestr("database.sql", dump)
        elif url.startswith("sqlite"):
            database_file = Path(url.split("///", 1)[1])
            archive.write(database_file, "database.sqlite")
        uploads = Path(settings.upload_path)
        for path in uploads.rglob("*"):
            if path.is_file():
                archive.write(path, Path("uploads") / path.relative_to(uploads))
        archive.writestr("backup.txt", f"created_at={datetime.now().isoformat()}\n")
    _logger.info("Backup written to %s", output)


def delete_attendees() -> None:
    """Forget staff flags and team assignments of an occurrence: `uv run delete-attendees <occurrence_id>`."""
    from app.shared.persistence.sqlalchemy_database import async_session_factory
    from app.ticketing.application.commands.assign_attendees import DeleteAttendeeAssignmentsCommand
    from app.ticketing.infrastructure.persistence.sqlalchemy_attendee_repository import (
        SqlAlchemyAttendeeAssignmentRepository,
    )

    logging.basicConfig(level=logging.INFO)
    if len(sys.argv) < 2:
        raise SystemExit("usage: delete-attendees <occurrence_id>")

    async def run() -> int:
        async with async_session_factory() as session, session.begin():
            return await DeleteAttendeeAssignmentsCommand(
                SqlAlchemyAttendeeAssignmentRepository(session)
            ).execute(int(sys.argv[1]))

    _logger.info("%s attendee assignments deleted", asyncio.run(run()))


def export_openapi() -> None:
    """Write the OpenAPI document used by the frontend's NSwag generation:
    `uv run export-openapi ../frontend/openapi.json`."""
    import json

    from app.main import app

    output = Path(sys.argv[1]) if len(sys.argv) > 1 else BACKEND_ROOT.parent / "frontend" / "openapi.json"
    output.write_text(json.dumps(app.openapi(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    _logger.warning("OpenAPI written to %s", output)
