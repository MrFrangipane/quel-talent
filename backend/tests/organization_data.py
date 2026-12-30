"""One of everything in an organization, made through the API, to check that no other one reaches it."""

from httpx import AsyncClient, Response

from tests.conftest import mjml, png_bytes

DEFINITION = {
    "description": "",
    "pages": [{"key": "p", "questions": [{"key": "diet", "label": "Régime", "type": "text"}]}],
}

MOODBOARD_FRAME = {"x": 0, "y": 0, "width": 40, "height": 30}


async def _post(client: AsyncClient, url: str, headers: dict, **content) -> dict:
    response = await client.post(f"/api/v1{url}", headers=headers, **content)
    assert response.status_code in (200, 201), f"{url}: {response.text}"
    return response.json()


async def _ok(response: Response) -> dict:
    assert response.is_success, response.text
    return response.json() if response.content else {}


async def fill(client: AsyncClient, headers: dict, colleague: dict, mark: str) -> dict[str, object]:
    """Creates the data as an admin of the organization, and the expenses of a colleague of theirs. Every name
    contains `mark`. Returns the ids."""

    async def post(url: str, **content) -> dict:
        return await _post(client, url, headers, **content)

    async def spend() -> dict:
        form = {**proof, "expense_type_id": expense_type["id"]}
        return await _post(client, "/expense-proofs", colleague, data=form, files=files)

    member = await _ok(await client.get("/api/v1/auth/me", headers=colleague))
    event = await post("/events", json={"name": f"{mark} fête", "emoji": "🎪"})
    edition = await post(f"/events/{event['id']}/editions", json={"name": f"{mark} 26", "date": "2026-03-14"})
    base = f"/editions/{edition['id']}"
    await _ok(
        await client.put(
            f"/api/v1{base}/helloasso", headers=headers, json={"helloasso_slugs": ["demo-week-end"]}
        )
    )
    department = await post("/departments", json={"name": f"{mark} bar", "emoji": "🍺"})
    expense_type = await post("/expense-types", json={"name": f"{mark} achat", "emoji": "🛒"})
    income_type = await post("/income-types", json={"name": f"{mark} vente", "emoji": "🛒"})
    state = await post(
        "/proof-states",
        json={"name": f"{mark} vérifié", "icon": "pi pi-check", "color": "info", "valid_for_report": True},
    )
    proof = {
        "event_id": event["id"],
        "edition_id": edition["id"],
        "department_id": department["id"],
        "amount": 12.5,
        "date": "2026-03-01",
        "description": f"{mark} dépense",
    }
    files = {"file": (f"{mark}.png", png_bytes(), "image/png")}
    reported = await spend()
    review = {"state_id": state["id"], "comment": f"{mark} ok"}
    await _ok(
        await client.put(f"/api/v1/expense-proofs/{reported['id']}/review", headers=headers, json=review)
    )
    report = await post("/expense-reports", json={"user_id": member["id"], "edition_id": edition["id"]})
    expense = await spend()
    income = await post("/income-proofs", data={**proof, "income_type_id": income_type["id"]}, files=files)
    await _ok(
        await client.put(
            f"/api/v1{base}/department-budgets/{department['id']}",
            headers=headers,
            json={"allocated_budget": 500, "chief_user_id": member["id"]},
        )
    )

    team = await post(f"{base}/teams", json={"name": f"{mark} équipe", "color": "#aa0000"})
    attendees = await _ok(await client.get(f"/api/v1{base}/attendees", headers=headers))
    attendee_id = attendees[0]["id"]
    await _ok(
        await client.put(
            f"/api/v1{base}/attendees/{attendee_id}",
            headers=headers,
            json={"is_staff": True, "team_id": team["id"]},
        )
    )
    await post(f"{base}/invitees/import", json={"text": f"{mark.lower()}@example.org", "group": f"{mark} g"})
    invitees = await _ok(await client.get(f"/api/v1{base}/invitees", headers=headers))
    survey = await post(
        "/surveys",
        json={
            "slug": f"{mark.lower()}-survey",
            "title": f"{mark} questionnaire",
            "edition_id": edition["id"],
            "definition": DEFINITION,
        },
    )

    volunteer = await post("/volunteers", json={"name": f"{mark} bénévole"})
    mission = await post(
        f"{base}/missions", json={"title": f"{mark} mission", "department_id": department["id"]}
    )
    await post(f"/missions/{mission['id']}/assignments", json={"volunteer_id": volunteer["id"]})
    task = await post(f"{base}/tasks", json={"title": f"{mark} tâche", "department_id": department["id"]})
    event_template = await post(
        "/event-templates",
        json={"name": f"{mark} modèle", "tasks": [{"title": f"{mark}", "department_id": department["id"]}]},
    )

    media = await post(f"{base}/media", files=files)
    moodboard_item = await post(f"{base}/moodboard/images", data=MOODBOARD_FRAME, files=files)
    moodboard_rectangle = await post(
        f"{base}/moodboard/rectangles", json={"frame": MOODBOARD_FRAME, "color": "#ec4899"}
    )
    moodboard_text = await post(
        f"{base}/moodboard/texts", json={"frame": MOODBOARD_FRAME, "text": f"{mark}", "text_size": "small"}
    )
    mail_template = await post(
        "/mail-templates", json={"name": f"{mark} infos", "subject": f"{mark}", "body_mjml": mjml(mark)}
    )
    campaign = await post(
        "/mail-campaigns",
        json={
            "recipient_filter": {"edition_id": edition["id"]},
            "template_id": mail_template["id"],
            "expected_recipient_count": 5,
            "client_request_id": "same-request-id",  # the browser of each organization may pick the same
        },
    )
    detail = await _ok(await client.get(f"/api/v1/mail-campaigns/{campaign['id']}", headers=headers))
    await post("/mail-suppressions", json={"email": f"{mark.lower()}-stop@example.org"})
    return {
        "user": member["id"],
        "event": event["id"],
        "edition": edition["id"],
        "department": department["id"],
        "expense_type": expense_type["id"],
        "income_type": income_type["id"],
        "state": state["id"],
        "expense": expense["id"],
        "income": income["id"],
        "report": report["report"]["id"],
        "team": team["id"],
        "attendee": attendee_id,
        "invitee": invitees["invitees"][0]["id"],
        "survey": survey["slug"],
        "volunteer": volunteer["id"],
        "mission": mission["id"],
        "task": task["id"],
        "event_template": event_template["id"],
        "media": media["id"],
        "moodboard_item": moodboard_item["id"],
        "moodboard_rectangle": moodboard_rectangle["id"],
        "moodboard_text": moodboard_text["id"],
        "media_url": media["url"],
        "mail_template": mail_template["id"],
        "campaign": campaign["id"],
        "delivery": detail["deliveries"][0]["id"],
        "suppression": f"{mark.lower()}-stop@example.org",
    }
