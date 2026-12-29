import datetime

import pytest

from app.legacy_import.infrastructure.persistence.sqlalchemy_legacy_data_store import (
    SqlAlchemyLegacyDataStore,
)
from app.planning.domain.models.planning import Mission
from tests.conftest import MEMBER, NEWCOMER, grant

DAY = datetime.date(2026, 10, 30)


def _mission(start: str | None = None, end: str | None = None, day: datetime.date | None = DAY) -> Mission:
    def time(value: str | None) -> datetime.time | None:
        return datetime.time.fromisoformat(value) if value else None

    return Mission(occurrence_id=1, title="Caisse", day=day, start=time(start), end=time(end))


@pytest.mark.parametrize(
    ("start", "end", "starts_at", "ends_at"),
    [
        ("20:30", "21:30", "2026-10-30T20:30", "2026-10-30T21:30"),
        ("23:30", "00:30", "2026-10-30T23:30", "2026-10-31T00:30"),
        ("23:00", "00:00", "2026-10-30T23:00", "2026-10-31T00:00"),
        ("00:00", "01:00", "2026-10-31T00:00", "2026-10-31T01:00"),  # the night of the 30th
        ("04:59", "06:00", "2026-10-31T04:59", "2026-10-31T06:00"),
        ("05:00", "06:00", "2026-10-30T05:00", "2026-10-30T06:00"),
    ],
)
def test_a_night_belongs_to_the_evening_before(start, end, starts_at, ends_at):
    mission = _mission(start, end)
    assert mission.starts_at == datetime.datetime.fromisoformat(starts_at)
    assert mission.ends_at == datetime.datetime.fromisoformat(ends_at)


async def _create(client, headers, setup_data, **fields) -> dict:
    response = await client.post(
        f"/api/v1/occurrences/{setup_data['occurrence_id']}/missions",
        headers=headers,
        json={"title": "Caisse", **fields},
    )
    assert response.status_code == 201, response.text
    return response.json()


async def _planning(client, headers, setup_data) -> dict:
    response = await client.get(
        f"/api/v1/occurrences/{setup_data['occurrence_id']}/planning", headers=headers
    )
    assert response.status_code == 200, response.text
    return response.json()


async def _assign(client, headers, mission: dict, **who):
    return await client.post(f"/api/v1/missions/{mission['id']}/assignments", headers=headers, json=who)


async def _lead_bar(client, admin, setup_data, headers, field: str = "chief_user_id") -> None:
    me = (await client.get("/api/v1/auth/me", headers=headers)).json()
    response = await client.put(
        f"/api/v1/occurrences/{setup_data['occurrence_id']}/department-budgets/{setup_data['bar_id']}",
        headers=admin,
        json={"allocated_budget": 0, field: me["id"]},
    )
    assert response.status_code == 200, response.text


async def test_missions_are_listed_in_order(client, organizer, member, setup_data):
    day = "2026-10-30"
    for fields in (
        {"title": "Minuit", "day": day, "start": "00:00"},
        {"title": "Fermeture", "day": day, "start": "23:30", "end": "00:00"},
        {"title": "Lendemain", "day": "2026-10-31", "start": "11:30"},
        {"title": "Journée", "day": day},
        {"title": "VJ"},
        {"title": "Installation", "day": day, "start": "14:00", "people_needed": 4, "place": "Le 211"},
    ):
        await _create(client, organizer, setup_data, **fields)
    planning = await _planning(client, member, setup_data)
    assert [m["title"] for m in planning["missions"]] == [
        "VJ",
        "Journée",
        "Installation",
        "Fermeture",
        "Minuit",
        "Lendemain",
    ]
    installation = planning["missions"][2]
    assert (installation["start"], installation["end"], installation["people_needed"]) == ("14:00", None, 4)
    assert not planning["can_edit_all"] and planning["editable_department_ids"] == []
    assert (await _planning(client, organizer, setup_data))["can_edit_all"]


@pytest.mark.parametrize(
    ("fields", "status"),
    [
        ({"start": "10:00"}, 400),  # a time needs a day
        ({"day": "2026-10-30", "end": "10:00"}, 400),  # an end needs a start
        ({"day": "2026-10-30", "start": "25:00"}, 422),
        ({"day": "2026-10-30", "start": "10:00Z"}, 422),
        ({"title": "  "}, 422),
        ({"people_needed": 0}, 422),
        ({"department_id": 999}, 400),
    ],
)
async def test_a_mission_must_make_sense(client, organizer, setup_data, fields, status):
    url = f"/api/v1/occurrences/{setup_data['occurrence_id']}/missions"
    response = await client.post(url, headers=organizer, json={"title": "Caisse", **fields})
    assert response.status_code == status, response.text


async def test_assign_a_volunteer_a_member_or_a_new_name(client, organizer, member, setup_data):
    mission = await _create(client, organizer, setup_data)
    freddy = (
        await client.post("/api/v1/volunteers", headers=organizer, json={"name": " Freddy ", "emoji": "🐢"})
    ).json()
    assert freddy["name"] == "Freddy"
    me = (await client.get("/api/v1/auth/me", headers=member)).json()
    pool = (await client.get("/api/v1/volunteers", headers=organizer)).json()
    assert me["id"] in [m["user_id"] for m in pool["members"]]

    assert (await _assign(client, organizer, mission, volunteer_id=freddy["id"])).status_code == 200
    assert (await _assign(client, organizer, mission, new_name="Jadou")).status_code == 200
    on_mission = (await _assign(client, organizer, mission, user_id=me["id"])).json()["assignments"]
    assert [a["name"] for a in on_mission][:2] == ["Freddy", "Jadou"] and len(on_mission) == 3

    # Twice the same person is refused, by either of their ids.
    assert (await _assign(client, organizer, mission, volunteer_id=freddy["id"])).status_code == 409
    assert (await _assign(client, organizer, mission, user_id=me["id"])).status_code == 409
    assert (await _assign(client, organizer, mission, volunteer_id=999)).status_code == 400
    assert (await _assign(client, organizer, mission)).status_code == 422

    # The member is a volunteer now, linked to their account.
    pool = (await client.get("/api/v1/volunteers", headers=organizer)).json()
    assert me["id"] in [v["user_id"] for v in pool["volunteers"]]
    assert me["id"] not in [m["user_id"] for m in pool["members"]]

    url = f"/api/v1/missions/{mission['id']}/assignments/{freddy['id']}"
    noted = (await client.put(url, headers=organizer, json={"note": "arrive à 16h"})).json()
    assert noted["assignments"][0]["note"] == "arrive à 16h"
    left = await client.delete(url, headers=organizer)
    assert [a["name"] for a in left.json()["assignments"]][0] == "Jadou"
    assert (await client.delete(url, headers=organizer)).status_code == 200  # already off
    assert (await client.put(url, headers=organizer, json={"note": ""})).status_code == 404


async def test_a_member_only_reads(client, organizer, member, setup_data):
    mission = await _create(client, organizer, setup_data, department_id=setup_data["bar_id"])
    jadou = (await _assign(client, organizer, mission, new_name="Jadou")).json()["assignments"][0]
    url = f"/api/v1/missions/{mission['id']}"
    person = f"{url}/assignments/{jadou['volunteer_id']}"
    refused = [
        await client.post(
            f"/api/v1/occurrences/{setup_data['occurrence_id']}/missions",
            headers=member,
            json={"title": "X", "department_id": setup_data["bar_id"]},
        ),
        await client.put(url, headers=member, json={"title": "X"}),
        await client.delete(url, headers=member),
        await _assign(client, member, mission, new_name="Moi"),
        await client.put(person, headers=member, json={"note": "x"}),
        await client.delete(person, headers=member),
        await client.post("/api/v1/volunteers", headers=member, json={"name": "Moi"}),
        await client.put(f"/api/v1/volunteers/{jadou['volunteer_id']}", headers=member, json={"name": "Moi"}),
    ]
    assert [response.status_code for response in refused] == [403] * len(refused)
    pool = (await client.get("/api/v1/volunteers", headers=member)).json()
    assert [v["name"] for v in pool["volunteers"]] == ["Jadou"]


@pytest.mark.parametrize("position", ["chief_user_id", "deputy_chief_user_id", "deputy_chief_2_user_id"])
async def test_a_chief_edits_their_department_only(client, admin, member, setup_data, position):
    bar, tech = setup_data["bar_id"], setup_data["tech_id"]
    await _lead_bar(client, admin, setup_data, member, position)
    assert (await _planning(client, member, setup_data))["editable_department_ids"] == [bar]

    mine = await _create(client, member, setup_data, department_id=bar)
    assert (await _assign(client, member, mine, new_name="Jadou")).status_code == 200
    url = f"/api/v1/missions/{mine['id']}"
    ok = await client.put(url, headers=member, json={"title": "Bar", "department_id": bar})
    assert ok.status_code == 200 and [a["name"] for a in ok.json()["assignments"]] == ["Jadou"]
    for department in (tech, None):  # nor give it away
        body = {"title": "Bar", "department_id": department}
        assert (await client.put(url, headers=member, json=body)).status_code == 403

    for department in (tech, None):
        other = await _create(client, admin, setup_data, department_id=department)
        body = {"title": "Bar", "department_id": bar}  # nor take one
        other_url = f"/api/v1/missions/{other['id']}"
        assert (await client.put(other_url, headers=member, json=body)).status_code == 403
        assert (await client.delete(other_url, headers=member)).status_code == 403
        assert (await _assign(client, member, other, new_name="X")).status_code == 403
    assert (await client.post("/api/v1/volunteers", headers=member, json={"name": "X"})).status_code == 403
    assert (await client.delete(url, headers=member)).status_code == 204


async def test_a_chief_has_no_right_on_another_edition(client, admin, member, setup_data):
    await _lead_bar(client, admin, setup_data, member)
    other = (
        await client.post(
            f"/api/v1/events/{setup_data['event_id']}/occurrences",
            headers=admin,
            json={"name": "2027", "date": "2027-03-14"},
        )
    ).json()
    response = await client.post(
        f"/api/v1/occurrences/{other['id']}/missions",
        headers=member,
        json={"title": "Bar", "department_id": setup_data["bar_id"]},
    )
    assert response.status_code == 403


async def test_volunteers_and_accounts(client, admin, organizer, setup_data):
    member = await grant(client, admin, MEMBER, ["staff"])
    no_role = await grant(client, admin, NEWCOMER, [])
    me = (await client.get("/api/v1/auth/me", headers=member)).json()
    outsider = (await client.get("/api/v1/auth/me", headers=no_role)).json()

    async def save(name: str, volunteer_id: int | None = None, **fields):
        body = {"name": name, **fields}
        if volunteer_id is None:
            return await client.post("/api/v1/volunteers", headers=organizer, json=body)
        return await client.put(f"/api/v1/volunteers/{volunteer_id}", headers=organizer, json=body)

    linked = (await save("Philippe", user_id=me["id"])).json()
    assert linked["account_name"]
    assert (await save("Phil", user_id=me["id"])).status_code == 409
    assert (await save("Nouveau", user_id=outsider["id"])).status_code == 400
    assert (await save("Personne", 999)).status_code == 404

    # Archived: no longer assignable, still shown where they are.
    mission = await _create(client, organizer, setup_data)
    await _assign(client, organizer, mission, volunteer_id=linked["id"])
    assert (await save("Philippe", linked["id"], user_id=me["id"], is_archived=True)).status_code == 200
    shown = (await _planning(client, organizer, setup_data))["missions"][0]["assignments"][0]
    assert shown["name"] == "Philippe" and shown["is_archived"]
    another = await _create(client, organizer, setup_data)
    assert (await _assign(client, organizer, another, volunteer_id=linked["id"])).status_code == 400


async def test_delete_a_mission_keeps_its_volunteers(client, organizer, setup_data):
    mission = await _create(client, organizer, setup_data)
    await _assign(client, organizer, mission, new_name="Jadou")
    url = f"/api/v1/missions/{mission['id']}"
    assert (await client.delete(url, headers=organizer)).status_code == 204
    assert (await client.delete(url, headers=organizer)).status_code == 404
    assert (await _planning(client, organizer, setup_data))["missions"] == []
    pool = (await client.get("/api/v1/volunteers", headers=organizer)).json()
    assert [v["name"] for v in pool["volunteers"]] == ["Jadou"]


async def test_unknown_occurrence(client, organizer):
    assert (await client.get("/api/v1/occurrences/999/planning", headers=organizer)).status_code == 404
    response = await client.post("/api/v1/occurrences/999/missions", headers=organizer, json={"title": "X"})
    assert response.status_code == 404


async def test_the_legacy_import_can_replace_an_edition_that_has_missions(
    client, organizer, setup_data, session_factory
):
    mission = await _create(client, organizer, setup_data, department_id=setup_data["bar_id"])
    await _assign(client, organizer, mission, new_name="Jadou")
    async with session_factory() as session, session.begin():
        await SqlAlchemyLegacyDataStore(session).replace_all({})
    pool = (await client.get("/api/v1/volunteers", headers=organizer)).json()
    assert [v["name"] for v in pool["volunteers"]] == ["Jadou"]
