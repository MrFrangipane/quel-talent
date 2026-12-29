from app.legacy_import.infrastructure.persistence.sqlalchemy_legacy_data_store import (
    SqlAlchemyLegacyDataStore,
)


async def _create(client, headers, setup_data, **fields) -> dict:
    response = await client.post(_url(setup_data), headers=headers, json={"title": "Courses", **fields})
    assert response.status_code == 201, response.text
    return response.json()


def _url(setup_data) -> str:
    return f"/api/v1/occurrences/{setup_data['occurrence_id']}/tasks"


async def _tasks(client, headers, setup_data) -> dict:
    response = await client.get(_url(setup_data), headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


async def _assign(client, headers, task: dict, assignee: dict | None):
    url = f"/api/v1/tasks/{task['id']}/assignee"
    return await client.put(url, headers=headers, json={"assignee": assignee})


async def _tick(client, headers, task: dict, is_done: bool = True):
    return await client.put(f"/api/v1/tasks/{task['id']}/done", headers=headers, json={"is_done": is_done})


async def _me(client, headers) -> dict:
    return (await client.get("/api/v1/auth/me", headers=headers)).json()


async def _lead_bar(client, admin, setup_data, headers) -> None:
    response = await client.put(
        f"/api/v1/occurrences/{setup_data['occurrence_id']}/department-budgets/{setup_data['bar_id']}",
        headers=admin,
        json={"allocated_budget": 0, "chief_user_id": (await _me(client, headers))["id"]},
    )
    assert response.status_code == 200, response.text


async def test_create_edit_and_delete(client, organizer, member, setup_data):
    await _create(client, organizer, setup_data, title="Un jour")
    truck = await _create(client, organizer, setup_data, title="  Camion ", due="2026-10-16")
    await _create(client, organizer, setup_data, title="Courses", due="2026-10-10")
    assert truck["title"] == "Camion" and truck["assignee"] is None and truck["done_at"] is None

    listed = await _tasks(client, member, setup_data)  # everyone reads them
    assert [t["title"] for t in listed["tasks"]] == ["Courses", "Camion", "Un jour"]
    assert not any(t["can_edit"] or t["can_tick"] for t in listed["tasks"])
    assert listed["can_edit_all"] is False and listed["editable_department_ids"] == []

    url = f"/api/v1/tasks/{truck['id']}"
    body = {"title": "Van", "department_id": setup_data["bar_id"], "due": None, "note": "20 m³"}
    changed = await client.put(url, headers=organizer, json=body)
    assert changed.status_code == 200 and {k: changed.json()[k] for k in body} == body
    wrong = {"title": "Van", "department_id": 999}
    assert (await client.put(url, headers=organizer, json=wrong)).status_code == 400
    assert (await client.put(url, headers=organizer, json={"title": " "})).status_code == 422

    assert (await client.delete(url, headers=organizer)).status_code == 204
    assert (await client.delete(url, headers=organizer)).status_code == 404
    missing = "/api/v1/occurrences/999/tasks"
    assert (await client.get(missing, headers=organizer)).status_code == 404
    assert (await client.post(missing, headers=organizer, json={"title": "X"})).status_code == 404


async def test_one_person_is_in_charge(client, organizer, member, setup_data):
    task = await _create(client, organizer, setup_data)
    added = await _assign(client, organizer, task, {"new_name": "Tinmar"})
    assert added.status_code == 200 and added.json()["assignee"]["name"] == "Tinmar"

    # Someone else replaces them. A member becomes a volunteer, linked to their account.
    member_id = (await _me(client, member))["id"]
    replaced = (await _assign(client, organizer, task, {"user_id": member_id})).json()
    pool = (await client.get("/api/v1/volunteers", headers=organizer)).json()["volunteers"]
    linked = next(v for v in pool if v["user_id"] == member_id)
    assert replaced["assignee"]["volunteer_id"] == linked["id"]

    archived = {"name": "Tinmar", "is_archived": True}
    tinmar_id = added.json()["assignee"]["volunteer_id"]
    await client.put(f"/api/v1/volunteers/{tinmar_id}", headers=organizer, json=archived)
    assert (await _assign(client, organizer, task, {"volunteer_id": tinmar_id})).status_code == 400
    assert (await _assign(client, organizer, task, {"volunteer_id": 999})).status_code == 400

    # Editing the task does not touch who is in charge; clearing it does.
    url = f"/api/v1/tasks/{task['id']}"
    edited = await client.put(url, headers=organizer, json={"title": "Courses bar"})
    assert edited.json()["assignee"]["volunteer_id"] == linked["id"]
    assert (await _assign(client, organizer, task, None)).json()["assignee"] is None


async def test_whoever_is_in_charge_ticks_their_task(client, organizer, member, setup_data):
    mine = await _create(client, organizer, setup_data)
    other = await _create(client, organizer, setup_data)
    await _assign(client, organizer, mine, {"user_id": (await _me(client, member))["id"]})
    seen = {t["id"]: t for t in (await _tasks(client, member, setup_data))["tasks"]}
    assert seen[mine["id"]]["can_tick"] and not seen[mine["id"]]["can_edit"]

    assert (await _tick(client, member, other)).status_code == 403
    done = await _tick(client, member, mine)
    assert done.status_code == 200 and done.json()["done_at"]
    # Ticked again by someone else: who did it does not change.
    again = (await _tick(client, organizer, mine)).json()
    assert (again["done_at"], again["done_by"]) == (done.json()["done_at"], done.json()["done_by"])
    undone = (await _tick(client, member, mine, is_done=False)).json()
    assert undone["done_at"] is None and undone["done_by"] == ""

    # Nothing else of it is theirs to change.
    url = f"/api/v1/tasks/{mine['id']}"
    assert (await client.put(url, headers=member, json={"title": "X"})).status_code == 403
    assert (await client.delete(url, headers=member)).status_code == 403
    assert (await _assign(client, member, mine, None)).status_code == 403
    assert (await _tick(client, member, {"id": 999})).status_code == 404


async def test_a_chief_edits_the_tasks_of_their_department(client, admin, member, setup_data):
    bar, tech = setup_data["bar_id"], setup_data["tech_id"]
    assert (await client.post(_url(setup_data), headers=member, json={"title": "X"})).status_code == 403
    await _lead_bar(client, admin, setup_data, member)

    mine = await _create(client, member, setup_data, department_id=bar)
    assert mine["can_edit"] and mine["can_tick"]
    assert (await _assign(client, member, mine, {"new_name": "Jadou"})).status_code == 200
    assert (await _tick(client, member, mine)).status_code == 200
    url = f"/api/v1/tasks/{mine['id']}"
    for department in (tech, None):
        body = {"title": "X", "department_id": department}
        assert (await client.post(_url(setup_data), headers=member, json=body)).status_code == 403
        assert (await client.put(url, headers=member, json=body)).status_code == 403  # nor give it away
        other = await _create(client, admin, setup_data, department_id=department)
        taken = {"title": "X", "department_id": bar}  # nor take one
        other_url = f"/api/v1/tasks/{other['id']}"
        assert (await client.put(other_url, headers=member, json=taken)).status_code == 403
        assert (await client.delete(other_url, headers=member)).status_code == 403
        assert (await _tick(client, member, other)).status_code == 403
    assert (await client.delete(url, headers=member)).status_code == 204


async def test_the_legacy_import_can_replace_an_edition_that_has_tasks(
    session_factory, client, organizer, setup_data
):
    task = await _create(client, organizer, setup_data)
    await _assign(client, organizer, task, {"new_name": "Tinmar"})
    async with session_factory() as session, session.begin():
        await SqlAlchemyLegacyDataStore(session).replace_all({})


async def test_my_tasks_are_mine_in_every_edition(client, admin, organizer, member, setup_data):
    url = "/api/v1/my-tasks"
    assert (await client.get(url, headers=member)).json() == {"is_linked": False, "tasks": []}

    me = {"user_id": (await _me(client, member))["id"]}
    for title, due in (("Un jour", None), ("Courses", "2026-10-29"), ("Camion", "2026-10-16")):
        task = await _create(client, organizer, setup_data, title=title, due=due)
        assert (await _assign(client, organizer, task, me)).status_code == 200
    someone = await _create(client, organizer, setup_data, title="Pas pour moi")
    await _assign(client, organizer, someone, {"new_name": "Tinmar"})
    assert (await _tick(client, member, task)).status_code == 200

    mine = (await client.get(url, headers=member)).json()
    assert mine["is_linked"] is True
    assert [t["title"] for t in mine["tasks"]] == ["Camion", "Courses", "Un jour"]
    assert [bool(t["done_at"]) for t in mine["tasks"]] == [True, False, False]
    assert all(t["occurrence_id"] == setup_data["occurrence_id"] for t in mine["tasks"])
    assert all(t["can_tick"] and not t["can_edit"] for t in mine["tasks"])

    # A deleted edition has nothing left to do.
    deleted = f"/api/v1/occurrences/{setup_data['occurrence_id']}/mark-deleted"
    assert (await client.post(deleted, headers=admin)).status_code < 300
    assert (await client.get(url, headers=member)).json()["tasks"] == []
