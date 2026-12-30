import io
import sqlite3
import zipfile
from datetime import timedelta

from app.config import settings
from app.main import app
from app.maintenance.dependencies import get_backup_bundler, get_database_dumper, get_download_link_signer
from app.maintenance.infrastructure.database_dumpers import SqliteDatabaseDumper
from app.maintenance.infrastructure.jwt_download_link_signer import JwtDownloadLinkSigner
from app.maintenance.infrastructure.zip_backup_bundler import ZipBackupBundler
from tests.conftest import TREASURER, grant


def _use_sources(tmp_path) -> None:
    database = tmp_path / "source.db"
    with sqlite3.connect(database) as connection:
        connection.execute("CREATE TABLE events (name TEXT)")
        connection.execute("INSERT INTO events VALUES ('Tomorolland')")
    uploads = tmp_path / "source-uploads"
    (uploads / "abcdefgh").mkdir(parents=True)
    (uploads / "abcdefgh" / "facture.pdf").write_bytes(b"%PDF-1.4")
    (uploads / "reports").mkdir()
    (uploads / "reports" / "1.pdf").write_bytes(b"%PDF-1.7" * 300_000)  # several chunks
    app.dependency_overrides[get_database_dumper] = lambda: SqliteDatabaseDumper(database)
    app.dependency_overrides[get_backup_bundler] = lambda: ZipBackupBundler(uploads)


async def test_backup_link_downloads_database_and_files(client, admin, tmp_path):
    _use_sources(tmp_path)

    link = await client.post("/api/v1/admin/backup/link", headers=admin)
    assert link.status_code == 200, link.text
    response = await client.get(link.json()["url"])  # no Authorization header: the token is enough

    assert response.status_code == 200, response.text
    assert "quel-talent-backup-" in response.headers["content-disposition"]
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        assert sorted(archive.namelist()) == [
            "backup.txt",
            "database.sqlite",
            "uploads/abcdefgh/facture.pdf",
            "uploads/reports/1.pdf",
        ]
        assert archive.read("uploads/reports/1.pdf") == b"%PDF-1.7" * 300_000
        exported = tmp_path / "exported.db"
        exported.write_bytes(archive.read("database.sqlite"))
    with sqlite3.connect(exported) as connection:
        assert connection.execute("SELECT name FROM events").fetchall() == [("Tomorolland",)]


async def test_backup_link_is_reserved_to_superusers(client, admin):
    """A backup holds every organization's data: being the admin of one is not enough."""
    other_admin = await grant(client, admin, TREASURER, ["admin"])
    assert (await client.post("/api/v1/admin/backup/link", headers=other_admin)).status_code == 403


async def test_backup_download_rejects_bad_or_expired_tokens(client, admin, tmp_path):
    _use_sources(tmp_path)
    assert (await client.get("/api/v1/admin/backup/download", params={"token": "nope"})).status_code == 401
    # An access token is not a download link.
    access_token = admin["Authorization"].removeprefix("Bearer ")
    response = await client.get("/api/v1/admin/backup/download", params={"token": access_token})
    assert response.status_code == 401

    app.dependency_overrides[get_download_link_signer] = lambda: JwtDownloadLinkSigner(
        settings.secret_key, timedelta(seconds=-1)
    )
    link = await client.post("/api/v1/admin/backup/link", headers=admin)
    assert (await client.get(link.json()["url"])).status_code == 401


async def test_backup_link_token_is_not_an_access_token(client, admin):
    link = (await client.post("/api/v1/admin/backup/link", headers=admin)).json()
    token = link["url"].split("token=")[1]
    response = await client.get("/api/v1/users", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401
