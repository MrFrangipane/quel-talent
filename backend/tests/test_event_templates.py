from app.legacy_import.infrastructure.persistence.sqlalchemy_legacy_data_store import (
    SqlAlchemyLegacyDataStore,
)

URL = "/api/v1/event-templates"
EMPTY = {
    "department_id": None,
    "days_before": None,
    "start": None,
    "end": None,
    "every_minutes": None,
    "place": "",
    "people_needed": None,
    "note": "",
}


async def _create(client, headers, name="Soirée", **lines) -> dict:
    response = await client.post(URL, headers=headers, json={"name": name, **lines})
    assert response.status_code == 201, response.text
    return response.json()


async def test_a_template_keeps_its_tasks_in_the_order_they_are_due(client, organizer, setup_data):
    lines = [
        {"title": "Un jour"},
        {"title": "Rendre le camion", "days_before": -1},
        {"title": "Affiches", "days_before": 30, "department_id": setup_data["bar_id"], "note": "A3"},
        {"title": "Courses", "days_before": 0},
    ]
    created = await _create(client, organizer, tasks=lines)
    titles = ["Affiches", "Courses", "Rendre le camion", "Un jour"]
    assert [line["title"] for line in created["tasks"]] == titles
    assert created["tasks"][0] == lines[2]

    # What is sent replaces everything.
    url = f"{URL}/{created['id']}"
    body = {"name": " Com ", "tasks": [lines[3]]}
    changed = await client.put(url, headers=organizer, json=body)
    assert changed.status_code == 200, changed.text
    await _create(client, organizer, name="bar")  # may still be empty
    listed = (await client.get(URL, headers=organizer)).json()
    assert [(t["name"], [line["title"] for line in t["tasks"]]) for t in listed] == [
        ("bar", []),
        ("Com", ["Courses"]),
    ]

    wrong = {"name": "X", "tasks": [{"title": "X", "department_id": 999}]}
    assert (await client.post(URL, headers=organizer, json=wrong)).status_code == 400
    for line in ({"title": " "}, {"title": "X", "days_before": 999}):
        refused = await client.post(URL, headers=organizer, json={"name": "X", "tasks": [line]})
        assert refused.status_code == 422
    assert (await client.delete(url, headers=organizer)).status_code == 204
    assert (await client.delete(url, headers=organizer)).status_code == 404
    assert (await client.put(url, headers=organizer, json=body)).status_code == 404


async def test_a_template_keeps_its_missions_in_the_order_they_were_given(client, organizer, setup_data):
    evening = {"days_before": 0, "start": "18:00", "end": "02:00", "every_minutes": 120}
    bar = {
        **evening,
        "title": "Bar",
        "department_id": setup_data["bar_id"],
        "people_needed": 2,
        "place": "211",
    }
    late = {"title": "Fermeture", "days_before": 0, "start": "02:00"}  # in the night that follows
    created = await _create(
        client, organizer, missions=[{"title": "Rangement", "days_before": -1}, late, bar, {"title": "VJ"},
        {"title": "Montage", "days_before": 1, "start": "14:00", "end": "18:00"}],
    )  # fmt: skip
    titles = ["Rangement", "Fermeture", "Bar", "VJ", "Montage"]
    assert [line["title"] for line in created["missions"]] == titles
    assert created["missions"][2] == {**EMPTY, **bar}

    url = f"{URL}/{created['id']}"
    changed = await client.put(url, headers=organizer, json={"name": "Soir", "missions": [late]})
    assert changed.status_code == 200, changed.text
    assert (await client.get(URL, headers=organizer)).json() == [changed.json()]
    assert changed.json()["missions"] == [{**EMPTY, **late}]
    assert (await client.delete(url, headers=organizer)).status_code == 204
    assert (await client.delete(url, headers=organizer)).status_code == 404
    assert (await client.put(url, headers=organizer, json={"name": "X", "missions": []})).status_code == 404


async def test_a_template_only_takes_what_can_become_missions(client, organizer):
    for wrong in (
        {"start": "18:00"},  # no day
        {"days_before": 0, "end": "18:00"},  # no start
        {"days_before": 0, "start": "18:00", "every_minutes": 60},  # nothing to cut
        {"days_before": 0, "start": "18:00", "end": "17:00", "every_minutes": 5},  # too many shifts
        {"department_id": 999},
    ):
        body = {"name": "X", "missions": [{"title": "X", **wrong}]}
        assert (await client.post(URL, headers=organizer, json=body)).status_code == 400, wrong
    body = {"name": "X", "missions": [{"title": "X", "days_before": 0, "start": "25:00"}]}
    assert (await client.post(URL, headers=organizer, json=body)).status_code == 422


async def test_members_read_the_templates_but_do_not_change_them(client, organizer, member):
    template = await _create(client, organizer)
    assert (await client.get(URL, headers=member)).json() == [template]
    body = {"name": "X"}
    assert (await client.post(URL, headers=member, json=body)).status_code == 403
    assert (await client.put(f"{URL}/{template['id']}", headers=member, json=body)).status_code == 403
    assert (await client.delete(f"{URL}/{template['id']}", headers=member)).status_code == 403


async def test_tasks_and_missions_are_added_together_or_not_at_all(
    client, admin, organizer, member, setup_data
):
    occurrence, bar, tech = setup_data["occurrence_id"], setup_data["bar_id"], setup_data["tech_id"]
    base = f"/api/v1/occurrences/{occurrence}"

    async def content() -> tuple[list, list]:
        tasks = (await client.get(f"{base}/tasks", headers=organizer)).json()["tasks"]
        missions = (await client.get(f"{base}/planning", headers=organizer)).json()["missions"]
        return [t["title"] for t in tasks], [(m["title"], m["day"], m["start"], m["end"]) for m in missions]

    async def send(headers, tasks=(), missions=(), url=base) -> int:
        body = {"tasks": list(tasks), "missions": list(missions)}
        return (await client.post(f"{url}/template-items", headers=headers, json=body)).status_code

    day = "2026-10-30"
    shifts = {"day": day, "start": "22:00", "end": "03:00", "every_minutes": 120, "people_needed": 2}
    fresh = [{"title": "Fûts", "department_id": bar, "due": "2026-10-16"}, {"title": "Glaçons"}]
    # Without a time, they stay as they were entered.
    untimed = [{"title": "Montage", "day": day}, {"title": "Démontage", "day": day}]
    assert await send(organizer, fresh, [{"title": "Bar", "department_id": bar, **shifts}, *untimed]) == 201
    expected = (
        ["Fûts", "Glaçons"],
        [
            ("Montage", day, None, None),
            ("Démontage", day, None, None),
            ("Bar", day, "22:00", "00:00"),
            ("Bar", day, "00:00", "02:00"),
            ("Bar", day, "02:00", "03:00"),
        ],
    )
    assert await content() == expected

    good, no_day = {"title": "Oui"}, {"title": "Non", "start": "10:00"}
    assert await send(organizer, [good], [good, no_day]) == 400
    assert await send(organizer, [good, {"title": "Non", "department_id": 999}], [good]) == 400
    assert await send(organizer) == 422
    assert await send(organizer, [good], url="/api/v1/occurrences/999") == 404

    # A chief: only for their department.
    member_id = (await client.get("/api/v1/auth/me", headers=member)).json()["id"]
    led = await client.put(
        f"{base}/department-budgets/{bar}",
        headers=admin,
        json={"allocated_budget": 0, "chief_user_id": member_id},
    )
    assert led.status_code == 200, led.text
    mine, other = {"title": "Bar", "department_id": bar}, {"title": "Son", "department_id": tech}
    assert await send(member, [mine], [other]) == 403
    assert await send(member, [other], [mine]) == 403
    assert await content() == expected
    assert await send(member, [mine], [mine]) == 201


async def test_the_templates_outlive_a_legacy_import(session_factory, client, organizer, setup_data):
    line = {"title": "Fûts", "department_id": setup_data["bar_id"]}
    await _create(client, organizer, tasks=[line], missions=[line])
    async with session_factory() as session, session.begin():
        await SqlAlchemyLegacyDataStore(session).replace_all({})
    [listed] = (await client.get(URL, headers=organizer)).json()
    assert listed["missions"] == [{**EMPTY, "title": "Fûts"}]
    assert listed["tasks"] == [{"title": "Fûts", "department_id": None, "days_before": None, "note": ""}]
