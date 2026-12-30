from app.identity.dependencies import get_identity_provider
from app.identity.domain.models.permission import Permission
from app.identity.domain.models.role import Role
from app.identity.domain.models.user import User
from app.identity.domain.services.identity_provider import IdpRole
from app.identity.infrastructure.auth.mock_identity_provider import DEV_PASSWORD, MockIdentityProvider
from app.main import app
from tests.conftest import ADMIN, MEMBER, NEWCOMER, login


async def test_login_rejects_wrong_password(client):
    response = await client.post("/api/v1/auth/login", json={"email": ADMIN, "password": "nope"})
    assert response.status_code == 401


async def test_first_user_becomes_admin_and_next_users_wait_for_roles(client, admin):
    me = (await client.get("/api/v1/auth/me", headers=admin)).json()
    assert set(me["roles"]) == set(Role)

    newcomer = await login(client, NEWCOMER)
    assert (await client.get("/api/v1/auth/me", headers=newcomer)).json()["roles"] == []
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
    body = {"name": "X", "surname": "Y", "roles": ["staff"], "is_active": True}
    assert (await client.put(f"/api/v1/users/{target['id']}", headers=member, json=body)).status_code == 403


async def test_admin_cannot_demote_itself(client, admin):
    me = (await client.get("/api/v1/auth/me", headers=admin)).json()
    body = {"name": "Ada", "surname": "Admin", "roles": ["staff"], "is_active": True}
    assert (await client.put(f"/api/v1/users/{me['id']}", headers=admin, json=body)).status_code == 400


async def test_deactivated_user_is_refused(client, admin, member):
    users = (await client.get("/api/v1/users", headers=admin)).json()
    target = next(u for u in users if "membre" in u["email"])
    body = {"name": "Mona", "surname": "Membre", "roles": ["staff"], "is_active": False}
    assert (await client.put(f"/api/v1/users/{target['id']}", headers=admin, json=body)).status_code == 200
    assert (await client.get("/api/v1/auth/me", headers=member)).status_code == 401
    response = await client.post(
        "/api/v1/auth/login", json={"email": target["email"], "password": DEV_PASSWORD}
    )
    assert response.status_code == 403


async def test_test_email_goes_to_users_with_roles(client, admin, member, email_sender):
    await login(client, NEWCOMER)  # no role: no email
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
    assert me["roles"] == []  # not the first user: waits for an admin


async def test_google_sign_in_rejects_bad_code_and_foreign_redirect(client):
    response = await client.post("/api/v1/auth/google/callback", json={"code": "forged"})
    assert response.status_code == 401
    response = await client.get(
        "/api/v1/auth/google/mock-consent", params={"redirect_uri": "https://evil.test/cb", "state": "x"}
    )
    assert response.status_code == 400


async def test_legacy_idp_roles_are_copied_once_at_first_login(client, admin):
    provider = MockIdentityProvider()
    legacy = [IdpRole("rol_1", "Staff"), IdpRole("rol_2", "Accountant"), IdpRole("rol_3", "Bar")]
    provider.legacy_roles["mock|membre"] = list(legacy)
    app.dependency_overrides[get_identity_provider] = lambda: provider

    member = await login(client, MEMBER)
    me = (await client.get("/api/v1/auth/me", headers=member)).json()
    assert set(me["roles"]) == {"staff", "accountant"}  # unknown "Bar" ignored
    assert provider.legacy_roles["mock|membre"] == legacy  # the IdP is left untouched

    # From then on roles live in the database: a revoked role does not come back from the IdP.
    body = {"name": "Mona", "surname": "Membre", "roles": ["staff"], "is_active": True}
    assert (await client.put(f"/api/v1/users/{me['id']}", headers=admin, json=body)).status_code == 200
    member = await login(client, MEMBER)
    assert (await client.get("/api/v1/auth/me", headers=member)).json()["roles"] == ["staff"]


async def test_the_api_tells_users_what_they_may_do(client, admin, member, treasurer):
    async def permissions(headers) -> set[str]:
        return set((await client.get("/api/v1/auth/me", headers=headers)).json()["permissions"])

    assert await permissions(await login(client, "nouveau@quel-talent.local")) == set()
    assert "submit_expenses" in await permissions(member)
    assert "review_expenses" not in await permissions(member)
    assert {"submit_expenses", "review_expenses"} <= await permissions(treasurer)  # those of both roles
    assert "manage_users" not in await permissions(treasurer)
    assert await permissions(admin) == set(Permission)


async def test_members_only_see_the_names_of_the_others(client, admin, member):
    await login(client, NEWCOMER)  # has no name yet: its email must not show instead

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
