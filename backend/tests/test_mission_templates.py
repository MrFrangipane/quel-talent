from app.legacy_import.infrastructure.persistence.sqlalchemy_legacy_data_store import (
    SqlAlchemyLegacyDataStore,
)

URL = "/api/v1/mission-templates"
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


async def _create(client, headers, *lines, name="Bar du soir") -> dict:
    response = await client.post(URL, headers=headers, json={"name": name, "lines": list(lines)})
    assert response.status_code == 201, response.text
    return response.json()


async def test_a_template_keeps_its_lines_in_the_order_they_were_given(client, organizer, setup_data):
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
        client, organizer, {"title": "Rangement", "days_before": -1}, late, bar, {"title": "VJ"},
        {"title": "Montage", "days_before": 1, "start": "14:00", "end": "18:00"},
    )  # fmt: skip
    titles = ["Rangement", "Fermeture", "Bar", "VJ", "Montage"]
    assert [line["title"] for line in created["lines"]] == titles
    assert created["lines"][2] == {**EMPTY, **bar}

    url = f"{URL}/{created['id']}"
    changed = await client.put(url, headers=organizer, json={"name": "Soir", "lines": [late]})
    assert changed.status_code == 200, changed.text
    assert (await client.get(URL, headers=organizer)).json() == [changed.json()]
    assert changed.json()["lines"] == [{**EMPTY, **late}]
    assert (await client.delete(url, headers=organizer)).status_code == 204
    assert (await client.delete(url, headers=organizer)).status_code == 404
    assert (await client.put(url, headers=organizer, json={"name": "X", "lines": []})).status_code == 404


async def test_what_has_the_same_time_stays_as_it_was_entered(client, organizer, setup_data):
    titles = ["Montage", "Démontage", "Chargement"]
    lines = [{"title": title, "days_before": 0} for title in titles]
    created = await _create(client, organizer, *lines)
    assert [line["title"] for line in created["lines"]] == titles

    occurrence = f"/api/v1/occurrences/{setup_data['occurrence_id']}"
    missions = [{"title": title, "day": "2026-10-30"} for title in titles]
    url = f"{occurrence}/missions/batch"
    assert (await client.post(url, headers=organizer, json={"missions": missions})).status_code == 201
    planning = (await client.get(f"{occurrence}/planning", headers=organizer)).json()
    assert [mission["title"] for mission in planning["missions"]] == titles


async def test_a_template_only_takes_what_can_become_missions(client, organizer):
    for wrong in (
        {"start": "18:00"},  # no day
        {"days_before": 0, "end": "18:00"},  # no start
        {"days_before": 0, "start": "18:00", "every_minutes": 60},  # nothing to cut
        {"days_before": 0, "start": "18:00", "end": "17:00", "every_minutes": 5},  # too many shifts
        {"department_id": 999},
    ):
        body = {"name": "X", "lines": [{"title": "X", **wrong}]}
        assert (await client.post(URL, headers=organizer, json=body)).status_code == 400, wrong
    body = {"name": "X", "lines": [{"title": "X", "days_before": 0, "start": "25:00"}]}
    assert (await client.post(URL, headers=organizer, json=body)).status_code == 422


async def test_members_read_the_templates_but_do_not_change_them(client, organizer, member):
    template = await _create(client, organizer)
    assert (await client.get(URL, headers=member)).json() == [template]
    body = {"name": "X", "lines": []}
    assert (await client.post(URL, headers=member, json=body)).status_code == 403
    assert (await client.put(f"{URL}/{template['id']}", headers=member, json=body)).status_code == 403
    assert (await client.delete(f"{URL}/{template['id']}", headers=member)).status_code == 403


async def test_missions_and_shifts_are_created_together_or_not_at_all(
    client, admin, organizer, member, setup_data
):
    occurrence, bar, tech = setup_data["occurrence_id"], setup_data["bar_id"], setup_data["tech_id"]
    url = f"/api/v1/occurrences/{occurrence}/missions/batch"

    async def planned() -> list[tuple]:
        planning = await client.get(f"/api/v1/occurrences/{occurrence}/planning", headers=organizer)
        return [(m["title"], m["day"], m["start"], m["end"]) for m in planning.json()["missions"]]

    async def send(headers, *missions) -> int:
        return (await client.post(url, headers=headers, json={"missions": list(missions)})).status_code

    day = "2026-10-30"
    shifts = {"day": day, "start": "22:00", "end": "03:00", "every_minutes": 120, "people_needed": 2}
    assert await send(organizer, {"title": "VJ"}, {"title": "Bar", "department_id": bar, **shifts}) == 201
    expected = [
        ("VJ", None, None, None),
        ("Bar", day, "22:00", "00:00"),
        ("Bar", day, "00:00", "02:00"),
        ("Bar", day, "02:00", "03:00"),
    ]
    assert await planned() == expected

    assert await send(organizer, {"title": "Oui"}, {"title": "Non", "start": "10:00"}) == 400
    assert await send(organizer) == 422
    missing = "/api/v1/occurrences/999/missions/batch"
    body = {"missions": [{"title": "X"}]}
    assert (await client.post(missing, headers=organizer, json=body)).status_code == 404

    # A chief: only for their department.
    member_id = (await client.get("/api/v1/auth/me", headers=member)).json()["id"]
    led = await client.put(
        f"/api/v1/occurrences/{occurrence}/department-budgets/{bar}",
        headers=admin,
        json={"allocated_budget": 0, "chief_user_id": member_id},
    )
    assert led.status_code == 200, led.text
    mine, other = {"title": "Fûts", "department_id": bar}, {"title": "Son", "department_id": tech}
    assert await send(member, mine, other) == 403
    assert await planned() == expected
    assert await send(member, mine) == 201


async def test_the_templates_outlive_a_legacy_import(session_factory, client, organizer, setup_data):
    await _create(client, organizer, {"title": "Fûts", "department_id": setup_data["bar_id"]})
    async with session_factory() as session, session.begin():
        await SqlAlchemyLegacyDataStore(session).replace_all({})
    listed = (await client.get(URL, headers=organizer)).json()
    assert listed[0]["lines"] == [{**EMPTY, "title": "Fûts"}]
