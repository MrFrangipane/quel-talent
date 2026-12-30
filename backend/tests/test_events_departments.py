import pytest

from app.shared.domain.icon_emojis import emoji_for_icon


async def test_event_and_edition_lifecycle(client, admin, member):
    event = await client.post("/api/v1/events", headers=admin, json={"name": "Gala", "emoji": "🎭"})
    assert event.status_code == 201
    event_id = event.json()["id"]
    assert (
        await client.post("/api/v1/events", headers=admin, json={"name": "Gala", "emoji": "✨"})
    ).status_code == 409
    assert (
        await client.post("/api/v1/events", headers=member, json={"name": "Z", "emoji": "✨"})
    ).status_code == 403

    edition = await client.post(
        f"/api/v1/events/{event_id}/editions", headers=admin, json={"name": "2025", "date": "2025-06-01"}
    )
    assert edition.status_code == 201
    edition_id = edition.json()["id"]
    duplicate = await client.post(
        f"/api/v1/events/{event_id}/editions", headers=admin, json={"name": "2025", "date": "2025-06-02"}
    )
    assert duplicate.status_code == 409

    assert (
        await client.post(f"/api/v1/editions/{edition_id}/mark-deleted", headers=admin)
    ).status_code == 200
    listed = (await client.get(f"/api/v1/editions?event_id={event_id}", headers=member)).json()
    assert listed == []
    with_deleted = await client.get(
        f"/api/v1/editions?event_id={event_id}&include_deleted=true", headers=member
    )
    assert [o["is_deleted"] for o in with_deleted.json()] == [True]
    await client.post(f"/api/v1/editions/{edition_id}/restore", headers=admin)

    update = await client.put(
        f"/api/v1/editions/{edition_id}",
        headers=admin,
        json={
            "name": "2025",
            "date": "2025-06-01",
            "helloasso_slugs": ["a", "a", "b"],
            "attendance_limit": 300,
            "ticket_price": 20,
            "budget_security_margin_percent": 15,
        },
    )
    assert update.json()["helloasso_slugs"] == ["a", "b"]
    assert (
        await client.put(f"/api/v1/editions/{edition_id}", headers=member, json=update.json())
    ).status_code == 403


async def test_department_budgets_default_to_zero_until_saved(
    client, admin, member, organizer, treasurer, setup_data
):
    edition_id = setup_data["edition_id"]
    budgets = (await client.get(f"/api/v1/editions/{edition_id}/department-budgets", headers=member)).json()
    assert [b["allocated_budget"] for b in budgets] == [0, 0]

    me = (await client.get("/api/v1/auth/me", headers=member)).json()
    url = f"/api/v1/editions/{edition_id}/department-budgets/{setup_data['bar_id']}"
    chief = {"allocated_budget": 0, "chief_user_id": me["id"]}
    assert (await client.put(url, headers=member, json=chief)).status_code == 403
    # Organizers set the team but not the allocation
    assert (
        await client.put(url, headers=organizer, json={"allocated_budget": 500, "chief_user_id": me["id"]})
    ).status_code == 403
    assert (await client.put(url, headers=organizer, json=chief)).status_code == 200
    response = await client.put(
        url, headers=treasurer, json={"allocated_budget": 500, "chief_user_id": me["id"]}
    )
    assert response.status_code == 200
    budgets = (await client.get(f"/api/v1/editions/{edition_id}/department-budgets", headers=member)).json()
    bar = next(b for b in budgets if b["department_id"] == setup_data["bar_id"])
    assert bar["allocated_budget"] == 500 and bar["chief_user_id"] == me["id"]


@pytest.mark.parametrize("emoji", ["🎪", "☀️", "👩🏽‍🍳", "🏳️‍🌈", "🇫🇷", "🏴󠁧󠁢󠁥󠁮󠁧󠁿", "1️⃣"])
async def test_an_emoji_can_be_made_of_several_characters(client, admin, emoji):
    response = await client.post(
        "/api/v1/departments", headers=admin, json={"name": "Bar", "emoji": f" {emoji} "}
    )
    assert response.status_code == 201
    assert response.json()["emoji"] == emoji


@pytest.mark.parametrize("path", ["events", "departments", "expense-types", "income-types"])
@pytest.mark.parametrize("emoji", ["", "x", "1", "🎪🎪", "pi pi-tag"])
async def test_only_one_emoji_is_accepted(client, admin, path, emoji):
    response = await client.post(f"/api/v1/{path}", headers=admin, json={"name": "Bar", "emoji": emoji})
    assert response.status_code == 422


def test_icons_become_emojis():
    assert emoji_for_icon("pi pi-truck", "🏷️") == emoji_for_icon("pi-truck", "🏷️") == "🚚"
    assert emoji_for_icon("pi pi-unknown", "🏷️") == emoji_for_icon(None, "🏷️") == "🏷️"
