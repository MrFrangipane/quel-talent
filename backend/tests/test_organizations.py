"""Creating and joining organizations, their own accounts and branding, and what works for all of them."""

import json
from datetime import datetime, timedelta

import httpx
import pytest
from sqlalchemy import select, text, update

from app.events.infrastructure.persistence.sqlalchemy_event_orm import EditionORM, EventORM
from app.mailing.application.commands.process_delivery_queue import ACCOUNT_PAUSE, ProcessDeliveryQueueCommand
from app.mailing.domain.services.mail_sender import MailAccount, MailAccountError, MailAccounts, MailIdentity
from app.mailing.domain.services.unsubscribe_links import UnsubscribeLinks
from app.mailing.infrastructure.brevo.brevo_mail_sender import BrevoMailSender
from app.mailing.infrastructure.console.console_mail_sender import ConsoleMailSender
from app.mailing.infrastructure.persistence.sqlalchemy_delivery_queue import SqlAlchemyDeliveryQueue
from app.mailing.infrastructure.persistence.sqlalchemy_mailing_orm import MailDeliveryORM
from app.organizations.domain.models.service_accounts import Secret, ServiceAccounts
from app.organizations.infrastructure.gateways.organization_ticketing_catalog import (
    EmptyTicketingCatalog,
    HelloAssoCatalogs,
)
from app.organizations.infrastructure.persistence.sqlalchemy_organization_orm import (
    OrganizationORM,
    ServiceAccountsORM,
)
from app.shared.domain.errors import NotFound
from app.shared.domain.services.secret_cipher import SecretUnreadable
from app.shared.infrastructure.security.fernet_secret_cipher import FernetSecretCipher
from app.shared.persistence.organization_scope import (
    OrganizationScopeError,
    enter_organization,
    every_organization,
)
from tests.conftest import ADMIN, ALL_ROLES, JOIN_SECRET, MEMBER, NEWCOMER, SLUG, join, login, png_bytes
from tests.organization_data import fill
from tests.test_legacy_import import identity_provider, legacy_backup, upload_root  # noqa: F401

URL = "/api/v1/admin/organizations"


async def _create(client, admin, name="Autre", slug="autre") -> dict:
    response = await client.post(URL, headers=admin, json={"name": name, "slug": slug})
    assert response.status_code == 201, response.text
    return response.json()


async def _first_admin(client, admin, organization: dict, email: str) -> dict[str, str]:
    """The whole path of a new organization: someone joins with its link, a superuser appoints them."""
    headers = {**await login(client, email), "X-Organization": organization["slug"]}
    joined = await client.post(f"/api/v1/join/{organization['join_secret']}", headers=headers)
    assert joined.json() == {"slug": organization["slug"]}
    members = (await client.get(f"{URL}/{organization['id']}/members", headers=admin)).json()
    member = next(m for m in members if m["email"] == email)
    response = await client.put(f"{URL}/{organization['id']}/admins/{member['id']}", headers=admin)
    assert response.status_code == 204, response.text
    return headers


# ── Superusers ────────────────────────────────────────────


async def test_a_new_organization_from_its_creation_to_its_first_admin(client, admin):
    organization = await _create(client, admin)
    first = await _first_admin(client, admin, organization, NEWCOMER)

    me = (await client.get("/api/v1/auth/me", headers=first)).json()
    assert [(a["slug"], a["roles"]) for a in me["organizations"]] == [("autre", ["admin"])]
    # Everything it needs to start with.
    states = (await client.get("/api/v1/proof-states", headers=first)).json()
    assert [s["name"] for s in states if s["is_default"]] == ["En attente"] and len(states) == 4
    for kind, own in (("expense-types", "Achat de matériel"), ("income-types", "Vente")):
        types = (await client.get(f"/api/v1/{kind}", headers=first)).json()
        assert {item["name"] for item in types} == {own, "Location de matériel", "Prestation de service"}
    # The same names as in another organization.
    for headers in (admin, first):
        response = await client.post("/api/v1/events", headers=headers, json={"name": "Fête", "emoji": "🎪"})
        assert response.status_code == 201, response.text


async def test_a_superuser_only_sees_names_and_emails_in_the_others(client, admin):
    organization = await _create(client, admin)
    await _first_admin(client, admin, organization, NEWCOMER)
    members = (await client.get(f"{URL}/{organization['id']}/members", headers=admin)).json()
    assert [set(member) for member in members] == [{"id", "name", "email", "is_admin"}]
    response = await client.get("/api/v1/events", headers={**admin, "X-Organization": "autre"})
    assert response.status_code == 403


async def test_only_superusers_manage_organizations(client, admin, member):
    assert (await client.get(URL, headers=member)).status_code == 403
    body = {"name": "X", "slug": "xx"}
    assert (await client.post(URL, headers=member, json=body)).status_code == 403


async def test_addresses_are_unique_and_simple(client, admin):
    await _create(client, admin)
    taken = await client.post(URL, headers=admin, json={"name": "Autre", "slug": "autre"})
    assert taken.status_code == 409
    for slug in ("Maj", "a b", "é-t-é", "-a", "a/b"):
        response = await client.post(URL, headers=admin, json={"name": "X", "slug": slug})
        assert response.status_code == 422, slug


async def test_an_inactive_organization_is_closed_until_reopened(client, admin, setup_data):
    async def set_active(is_active: bool) -> None:
        body = {"name": "Quel Talent !", "is_active": is_active}
        assert (await client.put(f"{URL}/1", headers=admin, json=body)).status_code == 200

    survey = {
        "slug": "public",
        "title": "T",
        "edition_id": setup_data["edition_id"],
        "definition": {"pages": []},
    }
    assert (await client.post("/api/v1/surveys", headers=admin, json=survey)).status_code == 201
    await set_active(False)
    assert (await client.get("/api/v1/events", headers=admin)).status_code == 403
    assert (await client.get("/api/v1/auth/me", headers=admin)).json()["organizations"] == []
    assert (await client.get(f"/api/v1/join/{JOIN_SECRET}")).status_code == 404
    assert (await client.get("/api/v1/public/surveys/public")).status_code == 404
    await set_active(True)
    assert (await client.get("/api/v1/events", headers=admin)).status_code == 200
    assert (await client.get("/api/v1/public/surveys/public")).status_code == 200


async def test_appointing_needs_a_member(client, admin):
    organization = await _create(client, admin)
    outsider = (await client.get("/api/v1/auth/me", headers=await login(client, MEMBER))).json()
    response = await client.put(f"{URL}/{organization['id']}/admins/{outsider['id']}", headers=admin)
    assert response.status_code == 404


# ── The organization of a request ──────────────────────────


async def test_requests_say_which_organization_they_are_about(client, admin):
    without = {"Authorization": admin["Authorization"]}
    assert (await client.get("/api/v1/events", headers=without)).status_code == 400
    await _create(client, admin)
    answers = [
        await client.get("/api/v1/events", headers={**admin, "X-Organization": slug})
        for slug in ("autre", "nothing-here")
    ]
    assert [answer.status_code for answer in answers] == [403, 403]
    assert answers[0].json() == answers[1].json()  # an outsider cannot tell which ones exist


async def test_roles_are_those_of_each_organization(client, admin, member):
    organization = await _create(client, admin)
    there = await _first_admin(client, admin, organization, MEMBER)
    assert (await client.get("/api/v1/users", headers=there)).status_code == 200
    assert (await client.get("/api/v1/users", headers=member)).status_code == 403


# ── Join link ─────────────────────────────────────────────


async def test_the_link_shows_the_organization_then_makes_a_member_without_role(client, admin):
    shown = await client.get(f"/api/v1/join/{JOIN_SECRET}")  # no account
    assert shown.status_code == 200 and shown.json()["name"] == "Quel Talent !"
    headers = await join(client, NEWCOMER)
    users = (await client.get("/api/v1/users", headers=admin)).json()
    assert [u["roles"] for u in users if u["email"] == NEWCOMER] == [[]]
    # Opening it again changes nothing, even for an admin.
    assert (await client.post(f"/api/v1/join/{JOIN_SECRET}", headers=headers)).status_code == 200
    assert (await client.post(f"/api/v1/join/{JOIN_SECRET}", headers=admin)).status_code == 200
    me = (await client.get("/api/v1/auth/me", headers=admin)).json()
    assert set(me["organizations"][0]["roles"]) == set(ALL_ROLES)


async def test_a_replaced_link_stops_working(client, admin):
    replaced = await client.post("/api/v1/organization/join-link/replace", headers=admin)
    secret = replaced.json()["secret"]
    assert (await client.get("/api/v1/organization/join-link", headers=admin)).json()["secret"] == secret
    assert (await client.get(f"/api/v1/join/{JOIN_SECRET}")).status_code == 404
    assert (await client.get(f"/api/v1/join/{secret}")).status_code == 200


async def test_joining_needs_an_account_and_guesses_are_limited(client):
    assert (await client.post(f"/api/v1/join/{JOIN_SECRET}")).status_code == 401
    statuses = [(await client.get(f"/api/v1/join/guess-{i}")).status_code for i in range(12)]
    assert statuses[0] == 404 and statuses[-1] == 429


# ── The database session ──────────────────────────────────


async def test_a_query_without_an_organization_fails(app_session_factory):
    async with app_session_factory() as session:
        for query in (
            select(EventORM),
            select(EventORM.name),
            update(EventORM).values(name="X"),
            select(EventORM.__table__),
            text("SELECT * FROM events"),
        ):
            with pytest.raises(OrganizationScopeError):
                await session.execute(query)
        with pytest.raises(OrganizationScopeError):
            await session.get(EventORM, 1)
        session.add(EventORM(name="X", emoji="x"))
        with pytest.raises(OrganizationScopeError):
            await session.flush()


@pytest.fixture
async def two_events(session_factory):
    """Event 1 of the first organization, event 2 of another."""
    async with session_factory() as session, session.begin():
        with every_organization(session):
            session.add(OrganizationORM(id=2, name="B", slug="b", join_secret="b"))
            await session.flush()
            session.add(EventORM(id=1, name="Fête", emoji="x", organization_id=1))
            session.add(EventORM(id=2, name="Fête", emoji="x", organization_id=2))
            await session.flush()


async def test_a_session_only_reads_and_writes_its_organization(session_factory, two_events):
    async with session_factory() as session, session.begin():
        assert await session.get(EventORM, 2) is None
        assert (await session.scalars(select(EventORM.id))).all() == [1]
        # What would escape the filter is refused.
        for query in (select(EventORM.__table__), text("SELECT * FROM events")):
            with pytest.raises(OrganizationScopeError):
                await session.execute(query)
        await session.execute(update(EventORM).values(name="Changed"))
        with pytest.raises(OrganizationScopeError):
            enter_organization(session, 2)
    async with session_factory() as session:
        with every_organization(session):
            names = (await session.execute(select(EventORM.id, EventORM.name))).all()
    assert dict(map(tuple, names)) == {1: "Changed", 2: "Fête"}


async def test_a_row_cannot_point_to_another_organization(session_factory, two_events):
    async with session_factory() as session:
        session.add(EditionORM(event_id=2, name="X", date=datetime(2026, 1, 1).date()))
        with pytest.raises(NotFound):
            await session.flush()


# ── Accounts on other services ────────────────────────────

ACCOUNTS = {
    "treasurer_email": "argent@example.org",
    "helloasso_organization": "mon-asso",
    "helloasso_client_id": "id",
    "helloasso_client_secret": "very-secret",
    "brevo_api_key": "xkeysib-secret",
    "mail_from_email": "asso@example.org",
    "mail_from_name": "",
}


async def test_saved_secrets_are_encrypted_and_never_shown(client, admin, session_factory):
    url = "/api/v1/organization/service-accounts"
    saved = await client.put(url, headers=admin, json=ACCOUNTS)
    assert saved.status_code == 200, saved.text
    shown = (await client.get(url, headers=admin)).json()
    assert shown == saved.json()
    assert (shown["helloasso_client_secret"], shown["brevo_api_key"]) == ("saved", "saved")
    assert "secret" not in "".join(map(str, shown.values()))
    async with session_factory() as session:
        row = await session.get(ServiceAccountsORM, 1)
        stored = row.brevo_api_key_encrypted
    assert stored and "xkeysib" not in stored

    # Left out: kept. Empty: removed.
    body = {**ACCOUNTS, "helloasso_client_secret": None, "brevo_api_key": ""}
    changed = (await client.put(url, headers=admin, json=body)).json()
    assert (changed["helloasso_client_secret"], changed["brevo_api_key"]) == ("saved", "missing")


async def test_secrets_of_another_key_must_be_entered_again(client, admin, session_factory):
    url = "/api/v1/organization/service-accounts"
    await client.put(url, headers=admin, json=ACCOUNTS)
    async with session_factory() as session, session.begin():
        row = await session.get(ServiceAccountsORM, 1)
        row.brevo_api_key_encrypted = other = FernetSecretCipher("another key").encrypt("x")
    body = {**ACCOUNTS, "helloasso_client_secret": None, "brevo_api_key": None}
    assert (await client.put(url, headers=admin, json=body)).json()["brevo_api_key"] == "unreadable"
    async with session_factory() as session:
        assert (await session.get(ServiceAccountsORM, 1)).brevo_api_key_encrypted == other  # left as it is


def test_without_a_key_nothing_is_saved_nor_read():
    cipher = FernetSecretCipher("")
    with pytest.raises(Exception, match="ENCRYPTION_KEY"):
        cipher.encrypt("x")
    with pytest.raises(SecretUnreadable):
        cipher.decrypt(FernetSecretCipher("a").encrypt("x"))


async def test_incomplete_accounts_are_refused(client, admin):
    for missing in ("helloasso_client_id", "mail_from_email"):
        response = await client.put(
            "/api/v1/organization/service-accounts", headers=admin, json={**ACCOUNTS, missing: ""}
        )
        assert response.status_code == 400, missing


def test_each_organization_has_its_own_helloasso_client():
    catalogs = HelloAssoCatalogs("api.test", 60, use_demo=False)
    account = ServiceAccounts(
        helloasso_organization="a", helloasso_client_id="i", helloasso_client_secret=Secret.of("s")
    )
    first = catalogs.of(1, account)
    assert catalogs.of(1, account) is first  # and its cache
    assert catalogs.of(2, account) is not first
    changed = ServiceAccounts(
        helloasso_organization="b", helloasso_client_id="i", helloasso_client_secret=Secret.of("s")
    )
    assert catalogs.of(1, changed) is not first
    assert isinstance(catalogs.of(3, ServiceAccounts()), EmptyTicketingCatalog)


# ── Sending for every organization ─────────────────────────


class _Accounts(MailAccounts):
    def __init__(self, senders: dict[int, ConsoleMailSender]):
        self._senders = senders

    async def get_account(self, organization_id: int) -> MailAccount:
        return MailAccount(
            self._senders[organization_id],
            MailIdentity(f"asso{organization_id}@x.org", f"Asso {organization_id}"),
        )


class _WrongKey(ConsoleMailSender):
    tries = 0

    async def send(self, mail):
        self.tries += 1
        raise MailAccountError("Brevo refused the email (401): Key not found")


@pytest.fixture
async def two_campaigns(client, admin, member) -> int:
    """5 emails waiting in each organization. Returns the id of the second."""
    organization = await _create(client, admin)
    other = await _first_admin(client, admin, organization, NEWCOMER)
    users = (await client.get("/api/v1/users", headers=other)).json()
    body = {"roles": ALL_ROLES}
    await client.put(f"/api/v1/users/{users[0]['id']}", headers=other, json=body)
    colleague = {**await login(client, MEMBER), "X-Organization": "autre"}
    await client.post(f"/api/v1/join/{organization['join_secret']}", headers=colleague)
    me = (await client.get("/api/v1/auth/me", headers=colleague)).json()
    await client.put(f"/api/v1/users/{me['id']}", headers=other, json={**body, "roles": ["staff"]})
    await fill(client, admin, member, "ALPHA")
    await fill(client, other, colleague, "BRAVO")
    return organization["id"]


def _sending(app_session_factory, senders, now) -> ProcessDeliveryQueueCommand:
    return ProcessDeliveryQueueCommand(
        SqlAlchemyDeliveryQueue(app_session_factory),
        _Accounts(senders),
        3,
        UnsubscribeLinks("https://qt.example.org"),
        now,
    )


async def test_organizations_take_turns_each_with_its_account(two_campaigns, app_session_factory):
    order: list[str] = []

    class Sender(ConsoleMailSender):
        async def send(self, mail):
            order.append(mail.from_email)

    senders = {1: Sender(), two_campaigns: Sender()}
    process = _sending(app_session_factory, senders, datetime.now)
    assert await process.execute(4) == 4
    assert order == ["asso1@x.org", f"asso{two_campaigns}@x.org"] * 2


async def test_a_wrong_key_does_not_hold_up_the_others(two_campaigns, app_session_factory, session_factory):
    wrong, working = _WrongKey(), ConsoleMailSender()
    clock = [datetime(2026, 1, 1)]
    process = _sending(app_session_factory, {1: wrong, two_campaigns: working}, lambda: clock[0])
    assert await process.execute(50) == 6
    assert wrong.tries == 1 and len(working.sent) == 5  # one refusal, then only the other's emails
    async with session_factory() as session:
        waiting = (await session.execute(select(MailDeliveryORM.status, MailDeliveryORM.attempts))).all()
    assert {tuple(row) for row in waiting} == {("queued", 0)}  # nothing lost, no attempt used

    clock[0] += ACCOUNT_PAUSE + timedelta(seconds=1)
    assert await process.execute(50) == 1 and wrong.tries == 2


async def test_an_inactive_organization_sends_nothing(two_campaigns, app_session_factory):
    async with app_session_factory() as session, session.begin():
        await session.execute(update(OrganizationORM).where(OrganizationORM.id == 1).values(is_active=False))
    closed, working = ConsoleMailSender(), ConsoleMailSender()
    await _sending(app_session_factory, {1: closed, two_campaigns: working}, datetime.now).execute(50)
    assert (len(closed.sent), len(working.sent)) == (0, 5)


@pytest.mark.parametrize(
    ("status", "body", "is_account_error"),
    [
        (401, {"code": "unauthorized"}, True),
        (402, {}, True),
        (429, {}, True),
        (400, {"code": "not_enough_credits"}, True),
        (400, {"code": "invalid_parameter"}, False),
        (500, {}, False),
    ],
)
async def test_brevo_answers_about_the_account_are_told_apart(monkeypatch, status, body, is_account_error):
    transport = httpx.MockTransport(lambda request: httpx.Response(status, text=json.dumps(body)))
    original = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **options: original(transport=transport, **options))
    from tests.test_mailing import MAIL

    with pytest.raises(Exception, match=str(status)) as error:
        await BrevoMailSender("https://brevo.test", "key").send(MAIL)
    assert isinstance(error.value, MailAccountError) == is_account_error


async def test_unsubscribing_from_one_keeps_the_others(client, admin, two_campaigns, session_factory):
    async with session_factory() as session:
        token = await session.scalar(select(MailDeliveryORM.unsubscribe_token).limit(1))
    answer = (await client.post(f"/api/v1/public/unsubscribe/{token}")).json()
    assert answer["organization"]["name"] == "Quel Talent !"
    other = {**await login(client, NEWCOMER), "X-Organization": "autre"}
    mine = (await client.get("/api/v1/mail-suppressions", headers=admin)).json()
    theirs = (await client.get("/api/v1/mail-suppressions", headers=other)).json()
    assert (len(mine), len(theirs)) == (2, 1)  # one each from `fill`


# ── Public links ──────────────────────────────────────────


async def test_survey_addresses_are_unique_across_organizations(client, admin, two_campaigns):
    """Their public links do not say which organization they are of."""
    assert (await client.get("/api/v1/public/surveys/alpha-survey")).status_code == 200
    editions = (await client.get("/api/v1/editions", headers=admin)).json()
    body = {
        "slug": "bravo-survey",
        "title": "T",
        "edition_id": editions[0]["id"],
        "definition": {"pages": []},
    }
    assert (await client.post("/api/v1/surveys", headers=admin, json=body)).status_code == 409
    shown = (await client.get("/api/v1/public/surveys/bravo-survey")).json()
    assert shown["organization"]["name"] == "Autre"


# ── Legacy import ─────────────────────────────────────────


async def test_import_only_touches_its_target(
    client,
    admin,
    two_campaigns,
    upload_root,  # noqa: F811
    session_factory,
):
    async def import_into(organization_id: int):
        return await client.post(
            f"{URL}/{organization_id}/legacy-import",
            headers=admin,
            files={"file": ("backup.zip", legacy_backup(), "application/zip")},
        )

    first = await import_into(two_campaigns)
    assert first.status_code == 200, first.text
    mine = (await client.get("/api/v1/events", headers=admin)).json()
    assert [event["name"] for event in mine] == ["ALPHA fête"]
    other = {**await login(client, NEWCOMER), "X-Organization": "autre"}
    events = {
        event["name"]: event["id"] for event in (await client.get("/api/v1/events", headers=other)).json()
    }
    assert set(events) == {"Frais Généraux", "Tomorolland"}
    # The ids of the backup that the first organization already uses are moved, and what points to them too.
    assert events["Frais Généraux"] != mine[0]["id"]
    editions = (await client.get("/api/v1/editions?include_deleted=true", headers=other)).json()
    assert {e["name"]: e["event_id"] for e in editions} == {
        "Festival 2025": events["Tomorolland"],
        "2025": events["Frais Généraux"],
    }
    proofs = (await client.get("/api/v1/expense-proofs", headers=other)).json()
    assert len(proofs) == 2 and all(p["edition_id"] in {e["id"] for e in editions} for p in proofs)
    assert any("notes de frais" in warning for warning in first.json()["warnings"])

    # The same backup elsewhere: its survey's address is taken.
    again = await import_into(1)
    assert again.status_code == 400 and "tmrld26-inscription" in again.json()["detail"]
    assert [e["name"] for e in (await client.get("/api/v1/events", headers=admin)).json()] == ["ALPHA fête"]


# ── Branding ──────────────────────────────────────────────


async def test_name_color_and_logo_show_everywhere(client, admin):
    url = "/api/v1/organization/branding"
    assert (await client.get(url, headers=admin)).json()["has_own_logo"] is False
    colored = await client.put(f"{url}/color", headers=admin, json={"color": "#12AB34"})
    assert colored.json()["color"] == "#12ab34"
    assert (await client.put(f"{url}/color", headers=admin, json={"color": "red"})).status_code == 422
    logo = await client.put(
        f"{url}/logo", headers=admin, files={"file": ("logo.png", png_bytes(1000, 500), "image/png")}
    )
    assert logo.status_code == 200 and logo.json()["has_own_logo"] is True
    logo_url = logo.json()["logo_url"]
    path = logo_url[logo_url.index("/api/v1") :]
    shown = await client.get(path)  # no account
    assert shown.status_code == 200 and shown.headers["content-type"] == "image/png"

    preview = (await client.get(f"/api/v1/join/{JOIN_SECRET}")).json()
    assert preview == {
        "name": "Quel Talent !",
        "color": "#12ab34",
        "logo_url": logo_url,
        "is_sandbox": False,
    }
    me = (await client.get("/api/v1/auth/me", headers=admin)).json()
    assert (me["organizations"][0]["color"], me["organizations"][0]["logo_url"]) == ("#12ab34", logo_url)
    # Emails follow, until their own style is saved.
    assert (await client.get("/api/v1/mail-style", headers=admin)).json()["color"] == "#12ab34"

    removed = (await client.delete(f"{url}/logo", headers=admin)).json()
    assert removed["has_own_logo"] is False and removed["logo_url"] != logo_url
    assert (await client.get(path)).status_code == 200  # emails already sent still show it


async def test_a_superuser_gives_a_logo_to_a_new_organization(client, admin):
    created = await _create(client, admin)
    files = {"file": ("logo.png", png_bytes(100, 100), "image/png")}
    logo = await client.put(f"{URL}/{created['id']}/logo", headers=admin, files=files)
    assert logo.status_code == 200, logo.text
    preview = (await client.get(f"/api/v1/join/{created['join_secret']}")).json()
    assert preview["logo_url"] == logo.json()["logo_url"]
    # Only its own changed.
    mine = (await client.get("/api/v1/organization/branding", headers=admin)).json()
    assert mine["has_own_logo"] is False

    assert (await client.put(f"{URL}/999/logo", headers=admin, files=files)).status_code == 404
    member = await login(client, MEMBER)
    assert (await client.put(f"{URL}/{created['id']}/logo", headers=member, files=files)).status_code == 403


async def test_a_logo_must_be_an_image(client, admin):
    url = "/api/v1/organization/branding/logo"
    for content in (b"not an image", b"<svg xmlns='http://www.w3.org/2000/svg'/>"):
        response = await client.put(url, headers=admin, files={"file": ("logo.png", content, "image/png")})
        assert response.status_code == 400
    assert (await client.get("/api/v1/public/logos/..%2Fsecret")).status_code == 404


async def test_test_emails_carry_the_name_of_the_organization(client, admin, email_sender):
    await client.put(f"{URL}/1", headers=admin, json={"name": "Les Copains", "is_active": True})
    await client.post("/api/v1/users/test-email", headers=admin)
    mail = email_sender.sent[-1]
    assert mail.recipients == [ADMIN]
    assert mail.subject == "Les Copains - Email de test"
    assert "Les Copains" in mail.html and f"/a/{SLUG}" in mail.html


# ── What is waiting in each organization ───────────────────


async def test_the_counts_say_how_much_is_to_do_in_each_organization(client, admin, member, setup_data):
    async def counts(headers) -> dict[str, int]:
        response = await client.get("/api/v1/my-todo-counts", headers=headers)
        assert response.status_code == 200, response.text
        return {item["slug"]: item["count"] for item in response.json()}

    async def give(headers, edition_id: int, kind: str, **fields) -> int:
        """A task or a mission of the member."""
        url = f"/api/v1/editions/{edition_id}/{kind}"
        created = await client.post(url, headers=headers, json={"title": "Caisse", **fields})
        assert created.status_code == 201, created.text
        id_ = created.json()["id"]
        me = {"user_id": member_id}
        if kind == "tasks":
            given = await client.put(f"/api/v1/tasks/{id_}/assignee", headers=headers, json=me)
        else:
            given = await client.post(f"/api/v1/missions/{id_}/assignments", headers=headers, json=me)
        assert given.is_success, given.text
        return id_

    member_id = (await client.get("/api/v1/auth/me", headers=member)).json()["id"]
    today = datetime.now()
    coming, past = [f"{today + timedelta(days=days):%Y-%m-%d}" for days in (30, -30)]
    other = await _create(client, admin)
    other_admin = await _first_admin(client, admin, other, NEWCOMER)
    event = await client.post("/api/v1/events", headers=other_admin, json={"name": "Bal", "emoji": "✨"})
    edition = await client.post(
        f"/api/v1/events/{event.json()['id']}/editions",
        headers=other_admin,
        json={"name": "1", "date": coming},
    )
    other_edition = edition.json()["id"]

    # In both organizations, but without a role in the other one yet: nothing about it.
    there = {**member, "X-Organization": "autre"}
    assert (await client.post(f"/api/v1/join/{other['join_secret']}", headers=there)).status_code == 200
    assert await counts(member) == {SLUG: 0}
    url = f"/api/v1/users/{member_id}"
    body = {"roles": ["staff"]}
    assert (await client.put(url, headers=other_admin, json=body)).status_code == 200
    assert await counts(member) == {SLUG: 0, "autre": 0}

    await give(admin, setup_data["edition_id"], "tasks")
    for day in (coming, past):  # what is past is no longer to do
        await give(other_admin, other_edition, "missions", day=day)
    late = await give(other_admin, other_edition, "tasks", due=past)  # but a late task still is
    # The same from anywhere, and only what is theirs.
    for headers in (member, there, {"Authorization": member["Authorization"]}):
        assert await counts(headers) == {SLUG: 1, "autre": 2}
    assert await counts(other_admin) == {"autre": 0}

    done = await client.put(f"/api/v1/tasks/{late}/done", headers=there, json={"is_done": True})
    assert done.status_code == 200, done.text
    assert await counts(member) == {SLUG: 1, "autre": 1}

    deleted = await client.post(f"/api/v1/editions/{other_edition}/mark-deleted", headers=other_admin)
    assert deleted.is_success
    assert await counts(member) == {SLUG: 1, "autre": 0}

    # Their access was taken away: nothing about it any more.
    taken = await client.put(url, headers=other_admin, json={**body, "is_active": False})
    assert taken.status_code == 200, taken.text
    assert await counts(member) == {SLUG: 1}
