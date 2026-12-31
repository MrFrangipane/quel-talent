import datetime
import uuid

import pytest

from app.legacy_import.infrastructure.persistence.sqlalchemy_legacy_data_store import (
    SqlAlchemyLegacyDataStore,
)
from app.planning.domain.models.planning import Mission
from app.planning.infrastructure.persistence.sqlalchemy_planning_repository import (
    SqlAlchemyMissionRepository,
)
from tests.conftest import NEWCOMER, grant

DAY = datetime.date(2026, 10, 30)


def _mission(start: str | None = None, end: str | None = None, day: datetime.date | None = DAY) -> Mission:
    def time(value: str | None) -> datetime.time | None:
        return datetime.time.fromisoformat(value) if value else None

    return Mission(edition_id=1, title="Caisse", day=day, start=time(start), end=time(end))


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


@pytest.mark.parametrize(
    ("start", "end", "over_at"),
    [
        ("20:30", "21:30", "2026-10-30T21:30"),
        ("23:30", "00:30", "2026-10-31T00:30"),
        ("20:30", None, "2026-10-31T05:00"),  # no end: until the end of the night
        (None, None, "2026-10-31T05:00"),
    ],
)
def test_when_a_mission_is_over(start, end, over_at):
    moment = datetime.datetime.fromisoformat(over_at)
    just_before = moment - datetime.timedelta(minutes=1)
    for mission in (_mission(start, end), _mission(start, end, day=None) if start is None else None):
        if mission:  # without a day, that of the edition
            assert mission.is_over(DAY, moment) and not mission.is_over(DAY, just_before)


def test_a_series_covers_the_whole_period():
    def times(start: str, end: str, minutes: int) -> list[str]:
        shifts = _mission(start, end).split(datetime.timedelta(minutes=minutes))
        # Each one starts when the one before ends, also once read back from its day and times.
        for before, after in zip(shifts, shifts[1:], strict=False):
            assert before.ends_at == after.starts_at
        return [f"{s.day:%d} {s.start:%H:%M}-{s.end:%H:%M}" for s in shifts]

    assert times("19:30", "00:00", 60) == [
        "30 19:30-20:30",
        "30 20:30-21:30",
        "30 21:30-22:30",
        "30 22:30-23:30",
        "30 23:30-00:00",  # shorter
    ]
    assert times("23:00", "02:00", 90) == ["30 23:00-00:30", "30 00:30-02:00"]  # still that night
    assert times("03:00", "07:00", 120) == ["30 03:00-05:00", "31 05:00-07:00"]  # the next morning
    assert times("10:00", "11:00", 120) == ["30 10:00-11:00"]


async def _create(client, headers, setup_data, **fields) -> dict:
    response = await client.post(
        f"/api/v1/editions/{setup_data['edition_id']}/missions",
        headers=headers,
        json={"title": "Caisse", **fields},
    )
    assert response.status_code == 201, response.text
    return response.json()


async def _planning(client, headers, setup_data) -> dict:
    response = await client.get(f"/api/v1/editions/{setup_data['edition_id']}/planning", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


async def _assign(client, headers, mission: dict, user_id: str):
    url = f"/api/v1/missions/{mission['id']}/assignments"
    return await client.post(url, headers=headers, json={"user_id": user_id})


async def _id(client, headers) -> str:
    return (await client.get("/api/v1/auth/me", headers=headers)).json()["id"]


async def _members(client, headers) -> dict[str, str]:
    response = await client.get("/api/v1/planning-members", headers=headers)
    assert response.status_code == 200, response.text
    return {member["user_id"]: member["name"] for member in response.json()}


async def _lead_bar(client, admin, setup_data, headers, field: str = "chief_user_id") -> None:
    me = (await client.get("/api/v1/auth/me", headers=headers)).json()
    response = await client.put(
        f"/api/v1/editions/{setup_data['edition_id']}/department-budgets/{setup_data['bar_id']}",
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
    url = f"/api/v1/editions/{setup_data['edition_id']}/missions"
    response = await client.post(url, headers=organizer, json={"title": "Caisse", **fields})
    assert response.status_code == status, response.text


async def test_assign_members(client, admin, organizer, member, setup_data):
    mission = await _create(client, organizer, setup_data)
    me, other = await _id(client, member), await _id(client, organizer)
    names = await _members(client, member)  # everyone sees them
    assert {me, other} <= set(names)

    assert (await _assign(client, organizer, mission, me)).status_code == 200
    on_mission = (await _assign(client, organizer, mission, other)).json()["assignments"]
    assert [(a["user_id"], a["name"]) for a in on_mission] == [(me, names[me]), (other, names[other])]

    assert (await _assign(client, organizer, mission, me)).status_code == 409
    assert (await _assign(client, organizer, mission, str(uuid.uuid4()))).status_code == 400
    assert (await _assign(client, organizer, mission, "Jadou")).status_code == 422  # not just a name
    without_role = await _id(client, await grant(client, admin, NEWCOMER, []))
    assert without_role not in await _members(client, organizer)
    assert (await _assign(client, organizer, mission, without_role)).status_code == 400

    url = f"/api/v1/missions/{mission['id']}/assignments/{me}"
    noted = (await client.put(url, headers=organizer, json={"note": "arrive à 16h"})).json()
    assert noted["assignments"][0]["note"] == "arrive à 16h"
    left = await client.delete(url, headers=organizer)
    assert [a["user_id"] for a in left.json()["assignments"]] == [other]
    assert (await client.delete(url, headers=organizer)).status_code == 200  # already off
    assert (await client.put(url, headers=organizer, json={"note": ""})).status_code == 404


async def test_a_deactivated_member_stays_where_they_are(client, admin, organizer, member, setup_data):
    me = await _id(client, member)
    mission = await _create(client, organizer, setup_data)
    name = (await _assign(client, organizer, mission, me)).json()["assignments"][0]["name"]
    left = await client.put(f"/api/v1/users/{me}", headers=admin, json={"roles": [], "is_active": False})
    assert left.status_code == 200, left.text

    shown = (await _planning(client, organizer, setup_data))["missions"][0]["assignments"]
    assert [(a["user_id"], a["name"]) for a in shown] == [(me, name)]
    assert me not in await _members(client, organizer)
    another = await _create(client, organizer, setup_data)
    assert (await _assign(client, organizer, another, me)).status_code == 400


async def test_a_member_only_reads(client, organizer, member, setup_data):
    mission = await _create(client, organizer, setup_data, department_id=setup_data["bar_id"])
    me, other = await _id(client, member), await _id(client, organizer)
    assert (await _assign(client, organizer, mission, other)).status_code == 200
    url = f"/api/v1/missions/{mission['id']}"
    person = f"{url}/assignments/{other}"
    refused = [
        await client.post(
            f"/api/v1/editions/{setup_data['edition_id']}/missions",
            headers=member,
            json={"title": "X", "department_id": setup_data["bar_id"]},
        ),
        await client.put(url, headers=member, json={"title": "X"}),
        await client.delete(url, headers=member),
        await _assign(client, member, mission, me),
        await client.put(person, headers=member, json={"note": "x"}),
        await client.delete(person, headers=member),
    ]
    assert [response.status_code for response in refused] == [403] * len(refused)


@pytest.mark.parametrize("position", ["chief_user_id", "deputy_chief_user_id", "deputy_chief_2_user_id"])
async def test_a_chief_edits_their_department_only(client, admin, member, setup_data, position):
    bar, tech = setup_data["bar_id"], setup_data["tech_id"]
    await _lead_bar(client, admin, setup_data, member, position)
    assert (await _planning(client, member, setup_data))["editable_department_ids"] == [bar]

    mine = await _create(client, member, setup_data, department_id=bar)
    someone = await _id(client, admin)
    assert (await _assign(client, member, mine, someone)).status_code == 200
    url = f"/api/v1/missions/{mine['id']}"
    ok = await client.put(url, headers=member, json={"title": "Bar", "department_id": bar})
    assert ok.status_code == 200 and [a["user_id"] for a in ok.json()["assignments"]] == [someone]
    for department in (tech, None):  # nor give it away
        body = {"title": "Bar", "department_id": department}
        assert (await client.put(url, headers=member, json=body)).status_code == 403

    for department in (tech, None):
        other = await _create(client, admin, setup_data, department_id=department)
        body = {"title": "Bar", "department_id": bar}  # nor take one
        other_url = f"/api/v1/missions/{other['id']}"
        assert (await client.put(other_url, headers=member, json=body)).status_code == 403
        assert (await client.delete(other_url, headers=member)).status_code == 403
        assert (await _assign(client, member, other, someone)).status_code == 403
    assert (await client.delete(url, headers=member)).status_code == 204


async def test_a_chief_has_no_right_on_another_edition(client, admin, member, setup_data):
    await _lead_bar(client, admin, setup_data, member)
    other = (
        await client.post(
            f"/api/v1/events/{setup_data['event_id']}/editions",
            headers=admin,
            json={"name": "2027", "date": "2027-03-14"},
        )
    ).json()
    response = await client.post(
        f"/api/v1/editions/{other['id']}/missions",
        headers=member,
        json={"title": "Bar", "department_id": setup_data["bar_id"]},
    )
    assert response.status_code == 403


async def test_create_a_series(client, admin, member, setup_data):
    await _lead_bar(client, admin, setup_data, member)
    url = f"/api/v1/editions/{setup_data['edition_id']}/missions/series"
    body = {
        "title": "Caisse",
        "department_id": setup_data["bar_id"],
        "day": "2026-10-30",
        "start": "19:30",
        "end": "00:00",
        "people_needed": 1,
        "every_minutes": 60,
    }
    created = await client.post(url, headers=member, json=body)
    assert created.status_code == 201, created.text
    listed = (await _planning(client, member, setup_data))["missions"]
    assert listed == created.json() and len({m["id"] for m in listed}) == 5
    assert all(m["people_needed"] == 1 and m["title"] == "Caisse" for m in listed)

    for change, expected in (
        ({"department_id": setup_data["tech_id"]}, 403),  # not the department they lead
        ({"end": None}, 400),
        ({"start": None, "end": None}, 400),
        ({"every_minutes": 0}, 422),
        ({"start": "10:00", "end": "09:00", "every_minutes": 5}, 400),  # far too many
    ):
        response = await client.post(url, headers=member, json={**body, **change})
        assert response.status_code == expected, response.text
    assert len((await _planning(client, member, setup_data))["missions"]) == 5  # none half created
    other = await client.post("/api/v1/editions/999/missions/series", headers=admin, json=body)
    assert other.status_code == 404


async def test_adding_the_same_person_twice_at_once(session_factory, client, admin, setup_data):
    """Both requests read the mission before either adds them."""
    mission = await _create(client, admin, setup_data, title="Bar")
    added = await _assign(client, admin, mission, await _id(client, admin))
    user_id = uuid.UUID(added.json()["assignments"][0]["user_id"])
    async with session_factory() as session, session.begin():
        missions = SqlAlchemyMissionRepository(session)
        assert await missions.add_assignment(mission["id"], user_id) is False
        assert len((await missions.find_mission_by_id(mission["id"])).assignments) == 1  # still usable


async def test_my_missions(client, admin, organizer, member, setup_data):
    async def mine() -> dict:
        response = await client.get("/api/v1/my-missions", headers=member)
        assert response.status_code == 200, response.text
        return response.json()

    assert await mine() == {"missions": []}

    member_id, other_id = await _id(client, member), await _id(client, organizer)
    late = await _create(client, admin, setup_data, title="Bar", day="2026-10-30", start="22:00")
    early = await _create(client, admin, setup_data, title="Caisse", day="2026-10-30", start="19:00")
    await _create(client, admin, setup_data, title="VJ")  # not theirs
    for mission in (late, early):
        assert (await _assign(client, admin, mission, member_id)).status_code == 200
    await _assign(client, admin, late, other_id)

    result = await mine()
    assert [m["title"] for m in result["missions"]] == ["Caisse", "Bar"]
    bar = result["missions"][1]
    assert bar["edition_id"] == setup_data["edition_id"]
    assert [a["user_id"] for a in bar["assignments"]] == [member_id, other_id]  # and who is with them
    assert (await client.get("/api/v1/my-missions", headers=admin)).json()["missions"] == []

    # Those of a deleted edition are no longer to do.
    url = f"/api/v1/editions/{setup_data['edition_id']}/mark-deleted"
    deleted = await client.post(url, headers=admin)
    assert deleted.status_code == 200, deleted.text
    assert (await mine())["missions"] == []


async def test_delete_a_mission_with_people_on_it(client, organizer, setup_data):
    mission = await _create(client, organizer, setup_data)
    await _assign(client, organizer, mission, await _id(client, organizer))
    url = f"/api/v1/missions/{mission['id']}"
    assert (await client.delete(url, headers=organizer)).status_code == 204
    assert (await client.delete(url, headers=organizer)).status_code == 404
    assert (await _planning(client, organizer, setup_data))["missions"] == []


async def test_unknown_edition(client, organizer):
    assert (await client.get("/api/v1/editions/999/planning", headers=organizer)).status_code == 404
    response = await client.post("/api/v1/editions/999/missions", headers=organizer, json={"title": "X"})
    assert response.status_code == 404


async def test_the_legacy_import_can_replace_an_edition_that_has_missions(
    client, organizer, setup_data, session_factory
):
    mission = await _create(client, organizer, setup_data, department_id=setup_data["bar_id"])
    await _assign(client, organizer, mission, await _id(client, organizer))
    async with session_factory() as session, session.begin():
        await SqlAlchemyLegacyDataStore(session).replace_all({})
