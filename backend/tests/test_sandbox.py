"""Sandboxes: what they are filled with, what is different in them, and that a reset erases nothing else."""

import logging
from datetime import date
from pathlib import Path

import pytest
from sqlalchemy import select, update

from app.erasure.infrastructure.persistence.sqlalchemy_organization_data import KEPT_BY_RESET
from app.main import app
from app.organizations.dependencies import get_ticketing_catalog
from app.sandbox.application.sample_data import SampleData
from app.shared.infrastructure.helloasso.demo_helloasso_catalog import DemoHelloAssoCatalog
from app.shared.infrastructure.ticketing.sandbox_ticketing_catalog import (
    NEXT_SLUG,
    PAST_SLUG,
    SandboxTicketingCatalog,
)
from app.shared.persistence.organization_scope import owned_tables
from app.shared.persistence.sqlalchemy_database import Base
from tests.conftest import ADMIN, MEMBER, login
from tests.organization_data import fill

SLUG = "essai"
URL = "/api/v1/admin/sandboxes"


@pytest.fixture
async def sandbox(client, admin) -> dict:
    """Its ticket sales are its own, not those of the other tests."""
    del app.dependency_overrides[get_ticketing_catalog]
    response = await client.post(URL, headers=admin, json={"name": "Essai", "slug": SLUG})
    assert response.status_code == 201, response.text
    return response.json()


async def _visitor(client, sandbox, email=MEMBER) -> dict[str, str]:
    headers = {**await login(client, email), "X-Organization": SLUG}
    response = await client.post(f"/api/v1/join/{sandbox['join_secret']}", headers=headers)
    assert response.status_code == 200, response.text
    return headers


async def _get(client, headers, url):
    response = await client.get(f"/api/v1{url}", headers=headers)
    assert response.status_code == 200, f"{url}: {response.text}"
    return response.json()


async def _rows(session_factory, organization_id: int) -> dict[str, list]:
    async with session_factory() as session:
        connection = await session.connection()
        rows = {}
        for table in owned_tables(dict(Base.metadata.tables)):
            query = select(table).where(table.c.organization_id == organization_id)
            rows[table.name] = sorted(map(repr, (await connection.execute(query)).all()))
        return rows


def _files(tmp_path: Path) -> set[str]:
    """Folders of proofs, and the files of the others."""
    root = tmp_path / "uploads"
    return {path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file()}


# ── Sample data ───────────────────────────────────────────


async def test_every_kind_of_data_has_a_sample(sandbox, session_factory):
    """A new table fails here until the sample data has some of it."""
    rows = await _rows(session_factory, sandbox["id"])
    assert {name for name, content in rows.items() if not content} == {"service_accounts"}


async def test_every_state_is_there_to_try(client, sandbox):
    visitor = await _visitor(client, sandbox)
    past, coming = sorted(await _get(client, visitor, "/editions"), key=lambda edition: edition["date"])
    assert date.fromisoformat(past["date"]) < date.today() < date.fromisoformat(coming["date"])

    async def expenses(edition: dict) -> list[str]:
        found = await _get(client, visitor, f"/expense-proofs?edition_id={edition['id']}")
        return [proof["state"]["name"] for proof in found]

    assert set(await expenses(past)) == {"Payé", "Rejeté", "Validé"}  # validated: an internal one
    assert (await expenses(coming)).count("En attente") == 10
    assert set(await expenses(coming)) == {"En attente", "Validé", "Rejeté"}

    invitees = (await _get(client, visitor, f"/editions/{coming['id']}/invitees"))["invitees"]
    assert {"ticket", "invited", "waitlisted", "offered", "declined"} <= {i["state"] for i in invitees}
    tasks = await _get(client, visitor, f"/editions/{coming['id']}/tasks")
    assert {task["done_at"] is not None for task in tasks["tasks"]} == {True, False}


async def test_ticket_sales_are_dated_from_the_day_it_was_filled():
    day = date(2026, 6, 15)

    async def read(slug):
        catalog = SandboxTicketingCatalog(day)
        return await catalog.list_payments(slug), await catalog.list_ticket_holders(slug)

    for slug in (PAST_SLUG, NEXT_SLUG):
        payments, holders = await read(slug)
        assert (payments, holders) == await read(slug)
        [event] = [item for item in await SandboxTicketingCatalog(day).list_events() if item.slug == slug]
        assert event.start_date.weekday() == 5
        assert max(payment.date for payment in payments).date() < day
        assert len({holder.id for holder in holders}) == len(holders)
        assert len({holder.order_id for holder in holders}) < len(holders)  # some orders hold several tickets
        assert all(holder.email.endswith("@example.org") for holder in holders)
    assert await SandboxTicketingCatalog(day).list_payments("autre") == []


# ── What is different in a sandbox ────────────────────────


async def test_those_who_join_can_try_nearly_everything(client, sandbox):
    visitor = await _visitor(client, sandbox)
    me = await _get(client, visitor, "/auth/me")
    [membership] = [item for item in me["organizations"] if item["slug"] == SLUG]
    assert membership["roles"] == ["accountant", "communication", "staff"]
    assert membership["is_sandbox"] is True
    for permission in ("manage_users", "manage_organization", "manage_configuration"):
        assert permission not in membership["permissions"]


async def test_nobody_reviews_their_own_expense_there_either(client, sandbox, admin):
    visitor = await _visitor(client, sandbox)
    [edition] = [e for e in await _get(client, visitor, "/editions") if e["date"] > date.today().isoformat()]
    [department, *_] = await _get(client, visitor, "/departments")
    [expense_type, *_] = await _get(client, visitor, "/expense-types")
    form = {
        "event_id": edition["event_id"],
        "edition_id": edition["id"],
        "department_id": department["id"],
        "expense_type_id": expense_type["id"],
        "amount": 5,
        "date": date.today().isoformat(),
        "description": "La mienne",
    }
    picture = (Path(__file__).parent.parent / "resources/sandbox/motif.png").read_bytes()
    created = await client.post(
        "/api/v1/expense-proofs", headers=visitor, data=form, files={"file": ("a.png", picture, "image/png")}
    )
    assert created.is_success, created.text
    [validated] = [s for s in await _get(client, visitor, "/proof-states") if s["name"] == "Validé"]

    async def review(proof_id: int) -> int:
        url = f"/api/v1/expense-proofs/{proof_id}/review"
        return (await client.put(url, headers=visitor, json={"state_id": validated["id"]})).status_code

    assert await review(created.json()["id"]) == 403
    proofs = await _get(client, visitor, f"/expense-proofs?edition_id={edition['id']}")
    [theirs, *_] = [p for p in proofs if p["description"] == "Lanternes en papier"]
    assert await review(theirs["id"]) == 200


async def test_no_email_leaves(client, sandbox, admin, email_sender, caplog):
    visitor = await _visitor(client, sandbox)
    editions = {e["id"]: e["date"] for e in await _get(client, visitor, "/editions")}
    coming = max(editions, key=editions.get)
    proofs = await _get(client, visitor, f"/expense-proofs?edition_id={coming}")
    [owner] = {p["user_id"] for p in proofs if p["description"] == "Bois pour l'arche"}
    with caplog.at_level(logging.INFO):
        response = await client.post(
            "/api/v1/expense-reports", headers=visitor, json={"user_id": owner, "edition_id": coming}
        )
    assert response.is_success, response.text
    assert email_sender.sent == []
    assert "Sandbox, email NOT sent" in caplog.text
    assert (await _get(client, visitor, "/mail-sender"))["delivers"] is False


async def test_it_has_no_account_on_other_services(client, sandbox, admin):
    await _visitor(client, sandbox, ADMIN)
    me = await _get(client, admin, "/auth/me")
    assert (
        await client.put(f"/api/v1/admin/organizations/{sandbox['id']}/admins/{me['id']}", headers=admin)
    ).status_code == 204
    headers = {**admin, "X-Organization": SLUG}
    accounts = {
        "treasurer_email": "a@example.org",
        "helloasso_organization": "",
        "helloasso_client_id": "",
        "helloasso_client_secret": None,
        "brevo_api_key": None,
        "mail_from_email": "",
        "mail_from_name": "",
    }
    url = "/api/v1/organization/service-accounts"
    assert (await client.put(url, headers=headers, json=accounts)).status_code == 200
    for account in (
        {"brevo_api_key": "xkeysib-1", "mail_from_email": "a@example.org"},
        {"helloasso_organization": "a", "helloasso_client_id": "b", "helloasso_client_secret": "c"},
    ):
        assert (await client.put(url, headers=headers, json={**accounts, **account})).status_code == 400


# ── Reset ─────────────────────────────────────────────────


async def test_a_reset_starts_again_and_touches_nothing_else(
    client, admin, member, session_factory, tmp_path
):
    await fill(client, admin, member, "ALPHA")
    others, others_files = await _rows(session_factory, 1), _files(tmp_path)
    del app.dependency_overrides[get_ticketing_catalog]
    sandbox = (await client.post(URL, headers=admin, json={"name": "Essai", "slug": SLUG})).json()
    visitor = await _visitor(client, sandbox)
    before, before_files = await _rows(session_factory, sandbox["id"]), _files(tmp_path) - others_files
    added = await client.post("/api/v1/event-templates", headers=visitor, json={"name": "De passage"})
    assert added.is_success, added.text

    response = await client.post(f"{URL}/{sandbox['id']}/reset", headers=admin)
    assert response.status_code == 204, response.text

    after, after_files = await _rows(session_factory, sandbox["id"]), _files(tmp_path) - others_files
    assert {name: len(rows) for name, rows in after.items()} == {
        name: len(rows) for name, rows in before.items()
    }
    assert "De passage" not in repr(after["event_templates"])
    for table in KEPT_BY_RESET:  # the visitor and their roles among them
        assert after[table] == before[table]
    assert len(after_files) == len(before_files) and not after_files & before_files
    assert await _rows(session_factory, 1) == others
    assert others_files <= _files(tmp_path)
    # The link still works.
    assert (await client.get(f"/api/v1/join/{sandbox['join_secret']}")).json()["is_sandbox"] is True


async def test_a_failed_reset_changes_nothing(client, admin, sandbox, session_factory, tmp_path, monkeypatch):
    before, before_files = await _rows(session_factory, sandbox["id"]), _files(tmp_path)

    async def fail(*_):
        raise RuntimeError("Out of paint")

    monkeypatch.setattr(SampleData, "_mailing", fail)  # the last step
    with pytest.raises(RuntimeError):
        await client.post(f"{URL}/{sandbox['id']}/reset", headers=admin)
    assert await _rows(session_factory, sandbox["id"]) == before
    assert _files(tmp_path) == before_files


async def test_a_file_another_organization_uses_is_kept(
    client, admin, member, sandbox, session_factory, tmp_path
):
    """Files are not sorted by organization on the disk: the same backup imported twice shares them."""
    app.dependency_overrides[get_ticketing_catalog] = DemoHelloAssoCatalog
    await fill(client, admin, member, "ALPHA")
    del app.dependency_overrides[get_ticketing_catalog]
    async with session_factory() as session, session.begin():
        connection = await session.connection()
        proofs = Base.metadata.tables["expense_proofs"]
        folder = await connection.scalar(
            select(proofs.c.upload_folder).where(proofs.c.organization_id == sandbox["id"])
        )
        await connection.execute(
            update(proofs).where(proofs.c.organization_id == 1).values(upload_folder=folder)
        )
    shared = {path for path in _files(tmp_path) if path.startswith(f"{folder}/")}
    assert shared
    response = await client.post(f"{URL}/{sandbox['id']}/reset", headers=admin)
    assert response.status_code == 204, response.text
    assert shared <= _files(tmp_path)


async def test_only_a_sandbox_can_be_reset(client, admin, member, session_factory):
    await fill(client, admin, member, "ALPHA")
    before = await _rows(session_factory, 1)
    response = await client.post(f"{URL}/1/reset", headers=admin)
    assert response.status_code == 400
    assert (await client.post(f"{URL}/999/reset", headers=admin)).status_code == 404
    assert (await client.post(f"{URL}/1/reset", headers=member)).status_code == 403
    assert (await client.post(URL, headers=member, json={"name": "X", "slug": "xx"})).status_code == 403
    assert await _rows(session_factory, 1) == before


async def test_an_organization_never_becomes_a_sandbox(client, admin):
    body = {"name": "Quel Talent !", "is_active": True, "is_sandbox": True, "sandbox_filled_on": "2026-01-01"}
    response = await client.put("/api/v1/admin/organizations/1", headers=admin, json=body)
    assert response.json()["is_sandbox"] is False


async def test_a_sandbox_receives_no_real_data(client, admin, sandbox):
    response = await client.post(
        f"/api/v1/admin/organizations/{sandbox['id']}/legacy-import",
        headers=admin,
        files={"file": ("backup.zip", b"", "application/zip")},
    )
    assert response.status_code == 400
    assert "bac à sable" in response.text
