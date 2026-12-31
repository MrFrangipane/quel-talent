"""Deleting an organization: all of it goes, and nothing of the others."""

from pathlib import Path

import pytest
from sqlalchemy import func, select, update

from app.erasure.infrastructure.persistence.sqlalchemy_organization_data import SqlAlchemyOrganizationData
from app.identity.infrastructure.persistence.sqlalchemy_user_orm import UserORM
from app.main import app
from app.organizations.dependencies import get_ticketing_catalog
from app.organizations.infrastructure.persistence.sqlalchemy_organization_orm import OrganizationORM
from app.shared.persistence.organization_scope import owned_tables
from app.shared.persistence.sqlalchemy_database import Base
from tests.conftest import MEMBER, SLUG, login, png_bytes
from tests.organization_data import fill

URL = "/api/v1/admin/organizations"
NAME = "Les Autres"


async def _rows(session_factory, organization_id: int) -> dict[str, list[str]]:
    async with session_factory() as session:
        connection = await session.connection()
        rows = {}
        for table in owned_tables(dict(Base.metadata.tables)):
            query = select(table).where(table.c.organization_id == organization_id)
            rows[table.name] = sorted(map(repr, (await connection.execute(query)).all()))
        return rows


def _files(tmp_path: Path) -> set[str]:
    root = tmp_path / "uploads"
    return {path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file()}


async def _count(session_factory, model) -> int:
    async with session_factory() as session:
        return await session.scalar(select(func.count()).select_from(model))


async def _set_active(client, admin, organization_id: int, name: str, is_active: bool) -> None:
    body = {"name": name, "is_active": is_active}
    response = await client.put(f"{URL}/{organization_id}", headers=admin, json=body)
    assert response.status_code == 200, response.text


@pytest.fixture
async def other(client, admin, member) -> dict:
    """A second organization, with the same two people and one of everything."""
    created = (await client.post(URL, headers=admin, json={"name": NAME, "slug": "autres"})).json()
    headers = {**admin, "X-Organization": "autres"}
    colleague = {**member, "X-Organization": "autres"}
    for person in (headers, colleague):
        assert (await client.post(f"/api/v1/join/{created['join_secret']}", headers=person)).is_success
    me = (await client.get("/api/v1/auth/me", headers=admin)).json()
    assert (await client.put(f"{URL}/{created['id']}/admins/{me['id']}", headers=admin)).is_success
    them = (await client.get("/api/v1/auth/me", headers=member)).json()
    granted = await client.put(
        f"/api/v1/users/{them['id']}", headers=headers, json={"roles": ["staff"], "is_active": True}
    )
    assert granted.is_success, granted.text
    await fill(client, headers, colleague, "BETA")
    logo = await client.put(
        "/api/v1/organization/branding/logo",
        headers=headers,
        files={"file": ("logo.png", png_bytes(100, 100), "image/png")},
    )
    assert logo.is_success, logo.text
    return created


async def test_everything_of_it_goes_and_nothing_of_the_others(
    client, admin, member, other, session_factory, tmp_path
):
    others_files = _files(tmp_path)
    await fill(client, admin, member, "ALPHA")
    rows, files = await _rows(session_factory, 1), _files(tmp_path) - others_files
    # Files are not sorted by organization on the disk: the same backup imported twice shares them.
    proofs = Base.metadata.tables["expense_proofs"]
    async with session_factory() as session, session.begin():
        connection = await session.connection()
        folder = await connection.scalar(select(proofs.c.upload_folder).where(proofs.c.organization_id == 1))
        await connection.execute(
            update(proofs).where(proofs.c.organization_id == other["id"]).values(upload_folder=folder)
        )
    users = await _count(session_factory, UserORM)
    assert any(path.startswith("logos/") for path in others_files)
    await _set_active(client, admin, other["id"], NAME, False)

    response = await client.post(f"{URL}/{other['id']}/delete", headers=admin, json={"name": NAME})
    assert response.status_code == 204, response.text
    assert not any((await _rows(session_factory, other["id"])).values())
    assert await _rows(session_factory, 1) == rows
    assert files <= _files(tmp_path)
    assert not any(path.startswith(("logos/", "media/")) for path in _files(tmp_path) & others_files)
    assert await _count(session_factory, UserORM) == users  # they may be in other organizations
    me = (await client.get("/api/v1/auth/me", headers=admin)).json()
    assert [organization["slug"] for organization in me["organizations"]] == [SLUG]
    assert (await client.get(f"/api/v1/join/{other['join_secret']}")).status_code == 404
    # Its address is free again.
    again = await client.post(URL, headers=admin, json={"name": NAME, "slug": "autres"})
    assert again.status_code == 201


async def test_an_active_organization_is_not_deleted(client, admin, other, session_factory, tmp_path):
    before, files = await _rows(session_factory, other["id"]), _files(tmp_path)
    response = await client.post(f"{URL}/{other['id']}/delete", headers=admin, json={"name": NAME})
    assert response.status_code == 400
    assert "Désactivez" in response.text
    assert await _rows(session_factory, other["id"]) == before
    assert _files(tmp_path) == files


async def test_its_name_is_asked_and_only_a_superuser_may(client, admin, member, other, session_factory):
    await _set_active(client, admin, other["id"], NAME, False)
    before = await _rows(session_factory, other["id"])
    url = f"{URL}/{other['id']}/delete"
    assert (await client.post(url, headers=admin, json={"name": "Quel Talent !"})).status_code == 400
    assert (await client.post(url, headers=admin, json={})).status_code == 422
    assert (await client.post(url, headers=member, json={"name": NAME})).status_code == 403
    assert (await client.post(f"{URL}/999/delete", headers=admin, json={"name": NAME})).status_code == 404
    assert await _rows(session_factory, other["id"]) == before


async def test_a_failure_changes_nothing(client, admin, other, session_factory, tmp_path, monkeypatch):
    await _set_active(client, admin, other["id"], NAME, False)
    before, files = await _rows(session_factory, other["id"]), _files(tmp_path)

    async def fail(*_):
        raise RuntimeError("No more ink")

    monkeypatch.setattr(SqlAlchemyOrganizationData, "without_used", fail)  # the last step before saving
    with pytest.raises(RuntimeError):
        await client.post(f"{URL}/{other['id']}/delete", headers=admin, json={"name": NAME})
    assert await _rows(session_factory, other["id"]) == before
    assert _files(tmp_path) == files


async def test_a_sandbox_goes_with_its_fictional_members(client, admin, session_factory, tmp_path):
    del app.dependency_overrides[get_ticketing_catalog]
    before, files = await _rows(session_factory, 1), _files(tmp_path)
    body = {"name": "Essai", "slug": "essai"}
    sandbox = (await client.post("/api/v1/admin/sandboxes", headers=admin, json=body)).json()
    visitor = {**await login(client, MEMBER), "X-Organization": "essai"}
    assert (await client.post(f"/api/v1/join/{sandbox['join_secret']}", headers=visitor)).is_success
    assert await _count(session_factory, UserORM) == 14  # the superuser, the visitor, twelve fictional ones

    response = await client.post(f"{URL}/{sandbox['id']}/delete", headers=admin, json={"name": "Essai"})
    assert response.status_code == 204, response.text
    assert not any((await _rows(session_factory, sandbox["id"])).values())
    assert await _count(session_factory, OrganizationORM) == 1
    assert await _count(session_factory, UserORM) == 2
    assert await _rows(session_factory, 1) == before
    assert _files(tmp_path) == files
