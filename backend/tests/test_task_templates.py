from app.legacy_import.infrastructure.persistence.sqlalchemy_legacy_data_store import (
    SqlAlchemyLegacyDataStore,
)

URL = "/api/v1/task-templates"


async def _create(client, headers, name="Communication", lines=()) -> dict:
    response = await client.post(URL, headers=headers, json={"name": name, "lines": list(lines)})
    assert response.status_code == 201, response.text
    return response.json()


async def test_a_template_keeps_its_lines_in_the_order_they_are_due(client, organizer, setup_data):
    lines = [
        {"title": "Un jour"},
        {"title": "Rendre le camion", "days_before": -1},
        {"title": "Affiches", "days_before": 30, "department_id": setup_data["bar_id"], "note": "A3"},
        {"title": "Courses", "days_before": 0},
    ]
    created = await _create(client, organizer, lines=lines)
    titles = ["Affiches", "Courses", "Rendre le camion", "Un jour"]
    assert [line["title"] for line in created["lines"]] == titles
    assert created["lines"][0] == lines[2]

    # What is sent replaces everything.
    url = f"{URL}/{created['id']}"
    body = {"name": " Com ", "lines": [lines[3]]}
    changed = await client.put(url, headers=organizer, json=body)
    assert changed.status_code == 200, changed.text
    await _create(client, organizer, name="bar")  # may still be empty
    listed = (await client.get(URL, headers=organizer)).json()
    assert [(t["name"], [line["title"] for line in t["lines"]]) for t in listed] == [
        ("bar", []),
        ("Com", ["Courses"]),
    ]

    wrong = {"name": "X", "lines": [{"title": "X", "department_id": 999}]}
    assert (await client.post(URL, headers=organizer, json=wrong)).status_code == 400
    for line in ({"title": " "}, {"title": "X", "days_before": 999}):
        refused = await client.post(URL, headers=organizer, json={"name": "X", "lines": [line]})
        assert refused.status_code == 422
    assert (await client.delete(url, headers=organizer)).status_code == 204
    assert (await client.delete(url, headers=organizer)).status_code == 404
    assert (await client.put(url, headers=organizer, json=body)).status_code == 404


async def test_members_read_the_templates_but_do_not_change_them(client, organizer, member):
    template = await _create(client, organizer)
    assert (await client.get(URL, headers=member)).json() == [template]
    body = {"name": "X", "lines": []}
    assert (await client.post(URL, headers=member, json=body)).status_code == 403
    assert (await client.put(f"{URL}/{template['id']}", headers=member, json=body)).status_code == 403
    assert (await client.delete(f"{URL}/{template['id']}", headers=member)).status_code == 403


async def test_tasks_are_created_together_or_not_at_all(client, admin, organizer, member, setup_data):
    occurrence, bar, tech = setup_data["occurrence_id"], setup_data["bar_id"], setup_data["tech_id"]
    url = f"/api/v1/occurrences/{occurrence}/tasks"

    async def titles() -> list[str]:
        return [t["title"] for t in (await client.get(url, headers=organizer)).json()["tasks"]]

    tasks = [{"title": "Fûts", "department_id": bar, "due": "2026-10-16"}, {"title": "Glaçons"}]
    created = await client.post(f"{url}/batch", headers=organizer, json={"tasks": tasks})
    assert created.status_code == 201, created.text
    assert [t["title"] for t in created.json()] == ["Fûts", "Glaçons"] == await titles()

    wrong = [{"title": "Oui"}, {"title": "Non", "department_id": 999}]
    refused = await client.post(f"{url}/batch", headers=organizer, json={"tasks": wrong})
    assert refused.status_code == 400
    assert (await client.post(f"{url}/batch", headers=organizer, json={"tasks": []})).status_code == 422
    missing = "/api/v1/occurrences/999/tasks/batch"
    assert (await client.post(missing, headers=organizer, json={"tasks": tasks})).status_code == 404

    # A chief: only for their department.
    member_id = (await client.get("/api/v1/auth/me", headers=member)).json()["id"]
    led = await client.put(
        f"/api/v1/occurrences/{occurrence}/department-budgets/{bar}",
        headers=admin,
        json={"allocated_budget": 0, "chief_user_id": member_id},
    )
    assert led.status_code == 200, led.text
    mixed = [{"title": "Bar", "department_id": bar}, {"title": "Son", "department_id": tech}]
    assert (await client.post(f"{url}/batch", headers=member, json={"tasks": mixed})).status_code == 403
    assert (await client.post(f"{url}/batch", headers=member, json={"tasks": mixed[:1]})).status_code == 201
    assert await titles() == ["Fûts", "Glaçons", "Bar"]


async def test_the_templates_outlive_a_legacy_import(session_factory, client, organizer, setup_data):
    line = {"title": "Fûts", "department_id": setup_data["bar_id"], "days_before": 7}
    await _create(client, organizer, lines=[line])
    async with session_factory() as session, session.begin():
        await SqlAlchemyLegacyDataStore(session).replace_all({})
    listed = (await client.get(URL, headers=organizer)).json()
    assert listed[0]["lines"] == [{**line, "department_id": None, "note": ""}]
