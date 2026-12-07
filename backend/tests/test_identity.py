from app.identity.infrastructure.auth.mock_identity_provider import DEV_PASSWORD
from tests.conftest import ADMIN, NEWCOMER, login


async def test_login_rejects_wrong_password(client):
    response = await client.post("/api/v1/auth/login", json={"email": ADMIN, "password": "nope"})
    assert response.status_code == 401


async def test_first_user_becomes_admin_and_next_users_wait_for_roles(client, admin):
    me = (await client.get("/api/v1/auth/me", headers=admin)).json()
    assert set(me["roles"]) == {"admin", "staff", "accountant"}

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
    users = (await client.get("/api/v1/users", headers=member)).json()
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
