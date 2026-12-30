"""Console scripts declared in pyproject.toml (`uv run migrate`, ...)."""

import asyncio
import logging
import sys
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
    """Zip a database dump (Postgres via pg_dump, or the SQLite file) and the uploads folder, like the
    admin page's backup download: `uv run backup output.zip`."""
    import tempfile

    from app.config import settings
    from app.maintenance.infrastructure.database_dumpers import database_dumper_for
    from app.maintenance.infrastructure.zip_backup_bundler import write_backup_zip

    logging.basicConfig(level=logging.INFO)
    if len(sys.argv) < 2:
        raise SystemExit("usage: backup <output.zip>")
    output = Path(sys.argv[1])
    with tempfile.TemporaryDirectory() as folder:
        dump = Path(folder) / "database"
        database_name = asyncio.run(database_dumper_for(settings.database_url).dump(dump))
        with output.open("wb") as file:
            write_backup_zip(file, dump, database_name, Path(settings.upload_path))
    _logger.info("Backup written to %s", output)


def delete_attendees() -> None:
    """Forget staff flags, team assignments and the invite list of an edition:
    `uv run delete-attendees <edition_id>`."""
    from sqlalchemy import select

    from app.events.infrastructure.persistence.sqlalchemy_event_orm import EditionORM
    from app.organizations.infrastructure.persistence import sqlalchemy_organization_orm  # noqa: F401
    from app.shared.persistence.organization_scope import enter_organization, every_organization
    from app.shared.persistence.sqlalchemy_database import async_session_factory
    from app.ticketing.application.commands.assign_attendees import DeleteAttendeeAssignmentsCommand
    from app.ticketing.infrastructure.persistence.sqlalchemy_attendee_repository import (
        SqlAlchemyAttendeeAssignmentRepository,
    )
    from app.ticketing.infrastructure.persistence.sqlalchemy_invitee_repository import (
        SqlAlchemyInviteeRepository,
    )

    logging.basicConfig(level=logging.INFO)
    if len(sys.argv) < 2:
        raise SystemExit("usage: delete-attendees <edition_id>")

    async def run() -> tuple[int, int]:
        edition_id = int(sys.argv[1])
        async with async_session_factory() as session, session.begin():
            with every_organization(session):
                organization_id = await session.scalar(
                    select(EditionORM.organization_id).where(EditionORM.id == edition_id)
                )
            if organization_id is None:
                raise SystemExit(f"No edition {edition_id}")
            enter_organization(session, organization_id)
            assignments = await DeleteAttendeeAssignmentsCommand(
                SqlAlchemyAttendeeAssignmentRepository(session)
            ).execute(edition_id)
            invitees = await SqlAlchemyInviteeRepository(session).delete_invitees(edition_id)
            return assignments, invitees

    assignments, invitees = asyncio.run(run())
    _logger.info("%s attendee assignments and %s invitees deleted", assignments, invitees)


def make_superuser() -> None:
    """Let someone who already logged in create organizations and take backups:
    `uv run make-superuser someone@example.org`. The first user of a new server already can."""
    from sqlalchemy import func, select

    from app.identity.infrastructure.persistence.sqlalchemy_user_orm import UserORM
    from app.shared.persistence.sqlalchemy_database import async_session_factory

    logging.basicConfig(level=logging.INFO)
    if len(sys.argv) < 2:
        raise SystemExit("usage: make-superuser <email>")
    email = sys.argv[1].strip().lower()

    async def run() -> None:
        async with async_session_factory() as session, session.begin():
            users = (await session.scalars(select(UserORM).where(func.lower(UserORM.email) == email))).all()
            if len(users) != 1:  # a password and a Google account can share an email
                raise SystemExit(f"{len(users)} accounts with this email: exactly one is needed")
            users[0].is_superuser = True

    asyncio.run(run())
    _logger.info("%s is now a superuser", email)


def export_openapi() -> None:
    """Write the OpenAPI document used by the frontend's NSwag generation:
    `uv run export-openapi ../frontend/openapi.json`."""
    import json

    from app.main import app

    output = Path(sys.argv[1]) if len(sys.argv) > 1 else BACKEND_ROOT.parent / "frontend" / "openapi.json"
    output.write_text(json.dumps(app.openapi(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    _logger.warning("OpenAPI written to %s", output)
