from app.identity.domain.models.permission import Permission
from app.identity.domain.models.user import User
from tests.conftest import ADMIN, JOIN_SECRET, MEMBER, NEWCOMER, SLUG, join, login


async def _membership(client, headers) -> dict | None:
    """What the user is told of the organization of the tests, None when they may not open it."""
    me = (await client.get("/api/v1/auth/me", headers=headers)).json()
    return next((organization for organization in me["organizations"] if organization["slug"] == SLUG), None)


async def test_login_rejects_wrong_password(client):
    response = await client.post("/api/v1/auth/login", json={"email": ADMIN, "password": "nope"})
    assert response.status_code == 401


async def test_first_user_is_a_superuser_and_next_users_wait_for_roles(client):
    first = await login(client, ADMIN)
    me = (await client.get("/api/v1/auth/me", headers=first)).json()
    assert me["is_superuser"] is True and me["organizations"] == []
    assert (await client.get("/api/v1/events", headers=first)).status_code == 403  # sees no data

    newcomer = await join(client, NEWCOMER)
    assert (await client.get("/api/v1/auth/me", headers=newcomer)).json()["is_superuser"] is False
    assert (await _membership(client, newcomer))["roles"] == []
    assert (await client.get("/api/v1/events", headers=newcomer)).status_code == 403


async def test_routes_require_a_token(client):
    assert (await client.get("/api/v1/events")).status_code == 401
    assert (
        await client.get("/api/v1/auth/me", headers={"Authorization": "Bearer garbage"})
    ).status_code == 401


async def test_user_updates_own_profile(client, member):
    response = await client.put("/api/v1/auth/me", headers=member, json={"name": "Mona", "surname": "Lisa"})
    assert response.status_code == 200
    assert response.json()["display_name"] == "Mona Lisa"


async def test_only_admin_manages_users(client, admin, member):
    users = (await client.get("/api/v1/users", headers=admin)).json()
    target = next(u for u in users if u["email"] == ADMIN)
    body = {"roles": ["staff"], "is_active": True}
    assert (await client.put(f"/api/v1/users/{target['id']}", headers=member, json=body)).status_code == 403


async def test_admin_cannot_rename_a_member(client, admin, member):
    """The account is shared by every organization of the member."""
    before = (await client.get("/api/v1/auth/me", headers=member)).json()
    body = {"name": "X", "surname": "Y", "roles": ["organizer"], "is_active": True}
    response = await client.put(f"/api/v1/users/{before['id']}", headers=admin, json=body)
    assert response.status_code == 200
    assert response.json()["roles"] == ["organizer"]
    after = (await client.get("/api/v1/auth/me", headers=member)).json()
    assert (after["name"], after["surname"]) == (before["name"], before["surname"])


async def test_admin_cannot_demote_itself(client, admin):
    me = (await client.get("/api/v1/auth/me", headers=admin)).json()
    body = {"roles": ["staff"], "is_active": True}
    assert (await client.put(f"/api/v1/users/{me['id']}", headers=admin, json=body)).status_code == 400


async def test_deactivated_user_is_refused(client, admin, member):
    users = (await client.get("/api/v1/users", headers=admin)).json()
    target = next(u for u in users if "membre" in u["email"])
    body = {"roles": ["staff"], "is_active": False}
    assert (await client.put(f"/api/v1/users/{target['id']}", headers=admin, json=body)).status_code == 200
    # They keep their account, for their other organizations, but this one is closed to them.
    member = await login(client, MEMBER)
    assert await _membership(client, member) is None
    assert (await client.get("/api/v1/events", headers=member)).status_code == 403
    # The link does not let them in again.
    assert (await client.post(f"/api/v1/join/{JOIN_SECRET}", headers=member)).status_code == 403


async def test_test_email_goes_to_users_with_roles(client, admin, member, email_sender):
    await join(client, NEWCOMER)  # no role: no email
    response = await client.post("/api/v1/users/test-email", headers=admin)
    assert response.status_code == 200
    assert sorted(response.json()["recipients"]) == sorted([ADMIN, "membre@quel-talent.local"])
    assert email_sender.sent[0].subject == "Quel Talent ! - Email de test"


async def test_google_sign_in_with_mock_provider(client, admin):
    state = "s" * 32
    response = await client.get("/api/v1/auth/google/authorize", params={"state": state})
    assert response.status_code == 200
    url = response.json()["url"]
    assert url.startswith("http://test/api/v1/auth/google/mock-consent?")

    consent = await client.get(url.removeprefix("http://test"))
    assert consent.status_code == 200
    assert "gaby@gmail.test" in consent.text
    assert "/login/callback?code=mock-google%3Agaby%40gmail.test&amp;state=" + state in consent.text

    response = await client.post("/api/v1/auth/google/callback", json={"code": "mock-google:gaby@gmail.test"})
    assert response.status_code == 200, response.text
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    me = (await client.get("/api/v1/auth/me", headers=headers)).json()
    assert me["email"] == "gaby@gmail.test"
    assert me["is_superuser"] is False and me["organizations"] == []  # must join one first


async def test_google_sign_in_rejects_bad_code_and_foreign_redirect(client):
    response = await client.post("/api/v1/auth/google/callback", json={"code": "forged"})
    assert response.status_code == 401
    response = await client.get(
        "/api/v1/auth/google/mock-consent", params={"redirect_uri": "https://evil.test/cb", "state": "x"}
    )
    assert response.status_code == 400


async def test_the_api_tells_users_what_they_may_do(client, admin, member, treasurer):
    async def permissions(headers) -> set[str]:
        return set((await _membership(client, headers))["permissions"])

    assert await permissions(await join(client, NEWCOMER)) == set()
    assert "submit_expenses" in await permissions(member)
    assert "review_expenses" not in await permissions(member)
    assert {"submit_expenses", "review_expenses"} <= await permissions(treasurer)  # those of both roles
    assert "manage_users" not in await permissions(treasurer)
    assert await permissions(admin) == set(Permission)


async def test_members_only_see_the_names_of_the_others(client, admin, member):
    await join(client, NEWCOMER)  # has no name yet: its email must not show instead

    assert (await client.get("/api/v1/users", headers=member)).status_code == 403
    names = (await client.get("/api/v1/users/names", headers=member)).json()

    assert all(set(user) == {"id", "full_name"} for user in names)
    assert sorted(user["full_name"] for user in names) == ["", "Ada Admin", "Mona Membre"]


async def test_communication_reaches_mailings_but_no_money_nor_users(client, communication, setup_data):
    edition = f"/api/v1/editions/{setup_data['edition_id']}"
    for path in (f"{edition}/invitees", f"{edition}/mail-contacts", "/api/v1/mail-templates"):
        assert (await client.get(path, headers=communication)).status_code == 200, path
    for path in ("/api/v1/users", "/api/v1/expense-proofs", f"{edition}/department-budgets"):
        assert (await client.get(path, headers=communication)).status_code == 403, path


def test_users_without_name_or_email_can_be_told_apart():
    first, second = User(idp_sub="", email=""), User(idp_sub="", email="")
    assert first.display_name.startswith("Compte ")
    assert first.display_name != second.display_name
    assert User(idp_sub="", email="new@x.test").display_name == "new@x.test"
