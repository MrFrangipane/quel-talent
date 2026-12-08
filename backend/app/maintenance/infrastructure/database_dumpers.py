import asyncio
import sqlite3
from pathlib import Path

from app.maintenance.domain.services.ports import DatabaseDumper
from app.shared.domain.errors import DomainError


class PgDumpDatabaseDumper(DatabaseDumper):
    """Plain SQL dump made by `pg_dump` (installed in the backend image), restorable with `psql`."""

    def __init__(self, database_url: str):
        self.database_url = database_url.replace("+asyncpg", "")

    async def dump(self, target: Path) -> str:
        try:
            process = await asyncio.create_subprocess_exec(
                "pg_dump",
                "--no-owner",
                "--file",
                str(target),
                self.database_url,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.PIPE,
            )
        except FileNotFoundError as error:
            raise DomainError("pg_dump n'est pas installé sur le serveur") from error
        _, stderr = await process.communicate()
        if process.returncode != 0:
            raise DomainError(f"pg_dump a échoué : {stderr.decode(errors='replace').strip()}")
        return "database.sql"


class SqliteDatabaseDumper(DatabaseDumper):
    """Consistent copy of the SQLite file (online backup API), for development."""

    def __init__(self, database_file: Path):
        self.database_file = database_file

    async def dump(self, target: Path) -> str:
        await asyncio.to_thread(self._copy, target)
        return "database.sqlite"

    def _copy(self, target: Path) -> None:
        source = sqlite3.connect(self.database_file)
        destination = sqlite3.connect(target)
        try:
            source.backup(destination)
        finally:
            destination.close()
            source.close()


def database_dumper_for(database_url: str) -> DatabaseDumper:
    if database_url.startswith("postgresql"):
        return PgDumpDatabaseDumper(database_url)
    if database_url.startswith("sqlite") and "///" in database_url:
        return SqliteDatabaseDumper(Path(database_url.split("///", 1)[1]))
    raise DomainError("Export impossible pour cette base de données")
