import random
from collections import Counter
from datetime import date, datetime

import pytest

from app.shared.domain.models.ticketing import TicketedEvent, TicketOption, TicketPayment, TicketPaymentState
from app.shared.infrastructure.helloasso.helloasso_catalog import payment_from_raw
from app.ticketing.domain.models.attendee import AttendeeAssignment
from app.ticketing.domain.services.sales_statistics import compute_ticket_sales, merge_ticket_sales
from app.ticketing.domain.services.team_assignment import TeamAssignmentError, assign_random_teams
from app.ticketing.infrastructure.persistence.sqlalchemy_attendee_orm import AttendeeAssignmentORM


@pytest.mark.parametrize(
    ("payments", "state"),
    [
        ([], TicketPaymentState.GIFT),
        ([{"state": "Authorized"}], TicketPaymentState.PAID),
        ([{"state": "Refunded"}], TicketPaymentState.REFUNDED),
        ([{"state": "Refunding"}], TicketPaymentState.REFUNDED),
        ([{"state": "Canceled"}], TicketPaymentState.REFUNDED),
        ([{"state": "Refused"}], TicketPaymentState.UNKNOWN),
    ],
)
def test_helloasso_payment_states(payments, state):
    order = {
        "id": 1,
        "date": "2026-01-01T10:00:00Z",
        "payer": {"email": "a@example.org"},
        "items": [{"amount": 1000, "user": {"firstName": "Alice", "lastName": "Martin"}}],
        "payments": payments,
    }
    assert payment_from_raw(order, 0).state is state


def test_random_teams_are_balanced_per_group():
    people = [AttendeeAssignment(f"a{i}", 1, is_staff=i < 3) for i in range(10)]
    assign_random_teams(people, [1, 2, 3], random.Random(1))
    non_staff = [p.team_id for p in people if not p.is_staff]
    assert sorted(non_staff.count(t) for t in (1, 2, 3)) == [2, 2, 3]
    staff = [p.team_id for p in people if p.is_staff]
    assert sorted(staff) == [1, 2, 3]


def test_random_teams_spread_the_remainder():
    people = [AttendeeAssignment(f"a{i}", 1, is_staff=i < 13) for i in range(163)]
    teams = list(range(1, 9))
    assign_random_teams(people, teams, random.Random(1))
    for group in (people, [p for p in people if p.is_staff], [p for p in people if not p.is_staff]):
        counts = Counter(p.team_id for p in group)
        assert set(counts) == set(teams)
        assert max(counts.values()) - min(counts.values()) == 1


def test_random_teams_keep_members_even_in_an_overfilled_team():
    people = [AttendeeAssignment(f"a{i}", 1, team_id=1 if i < 5 else None) for i in range(8)]
    assign_random_teams(people, [1, 2, 3], random.Random(1))
    assert all(p.team_id == 1 for p in people[:5])
    assert sorted(Counter(p.team_id for p in people[5:]).items()) in ([(2, 1), (3, 2)], [(2, 2), (3, 1)])


def test_random_teams_reshuffle_everyone():
    people = [AttendeeAssignment(f"a{i}", 1, is_staff=i == 0, team_id=1) for i in range(9)]
    assign_random_teams(people, [1, 2, 3], random.Random(1), reshuffle=True)
    assert sorted(Counter(p.team_id for p in people).values()) == [3, 3, 3]
    assert [p.is_staff for p in people] == [True] + [False] * 8


def test_random_teams_need_a_team():
    with pytest.raises(TeamAssignmentError):
        assign_random_teams([AttendeeAssignment("a", 1)], [])


def test_ticket_sales_are_cumulative_and_merge_carries_last_value():
    event = TicketedEvent(
        "e", "E", "", datetime(2026, 1, 1), datetime(2026, 1, 3), [TicketOption(1, "Repas", 10)]
    )
    payments = [
        TicketPayment(1, datetime(2026, 1, 1, 10), TicketPaymentState.PAID, 30, "x", 5, [1]),
        TicketPayment(2, datetime(2026, 1, 3, 10), TicketPaymentState.REFUNDED, 20, "y"),
        TicketPayment(3, datetime(2026, 1, 3, 11), TicketPaymentState.GIFT, 0, "z"),
    ]
    sales = compute_ticket_sales(event, payments, today=date(2026, 6, 1))
    assert sales.labels == ["01/01/2026", "02/01/2026", "03/01/2026"]
    assert sales.values == [1, 1, 2]
    assert (sales.total_amount, sales.total_patron, sales.total_options) == (30, 5, 10)

    other = compute_ticket_sales(event, payments[:1], today=date(2026, 1, 1))
    merged = merge_ticket_sales([sales, other])
    assert merged.values == [2, 2, 3] and merged.tickets_sold == 3


async def test_attendees_teams_and_csv(client, organizer, treasurer, setup_data):
    edition_id = setup_data["edition_id"]
    attendees = (await client.get(f"/api/v1/editions/{edition_id}/attendees", headers=organizer)).json()
    assert len(attendees) == 5  # the refunded ticket is excluded
    assert all(a["team_id"] is None and not a["is_staff"] for a in attendees)

    red = (
        await client.post(
            f"/api/v1/editions/{edition_id}/teams",
            headers=organizer,
            json={"name": "Rouge", "color": "#ff0000"},
        )
    ).json()
    blue = (
        await client.post(
            f"/api/v1/editions/{edition_id}/teams",
            headers=organizer,
            json={"name": "Bleue", "color": "0000ff"},
        )
    ).json()
    assert blue["color"] == "#0000ff"

    staff = attendees[0]
    response = await client.put(
        f"/api/v1/editions/{edition_id}/attendees/{staff['id']}",
        headers=organizer,
        json={"is_staff": True, "team_id": red["id"]},
    )
    assert response.json()["is_staff"] is True

    assigned = (
        await client.post(f"/api/v1/editions/{edition_id}/attendees/assign-random-teams", headers=organizer)
    ).json()
    assert all(a["team_id"] in (red["id"], blue["id"]) for a in assigned)
    teams = (await client.get(f"/api/v1/editions/{edition_id}/teams", headers=organizer)).json()
    assert sum(t["headcount"] for t in teams) == 5

    csv = await client.get(f"/api/v1/editions/{edition_id}/attendees/csv", headers=treasurer)
    assert (
        csv.status_code == 200 and csv.text.splitlines()[0] == "email,name,surname,is_staff,team,paid_options"
    )
    assert "Festival-2026-participants.csv" in csv.headers["content-disposition"]

    assert (await client.delete(f"/api/v1/teams/{red['id']}", headers=organizer)).status_code == 204
    attendees = (await client.get(f"/api/v1/editions/{edition_id}/attendees", headers=organizer)).json()
    assert red["id"] not in [a["team_id"] for a in attendees]


async def test_reshuffle_rename_and_headcount_without_refunded_attendees(
    client, organizer, setup_data, session_factory
):
    base = f"/api/v1/editions/{setup_data['edition_id']}"
    teams = [
        (
            await client.post(f"{base}/teams", headers=organizer, json={"name": name, "color": "#ff0000"})
        ).json()
        for name in ("Bleue", "Rouge")
    ]
    async with session_factory() as session, session.begin():
        session.add(
            AttendeeAssignmentORM(
                attendee_id="refunded", edition_id=setup_data["edition_id"], team_id=teams[0]["id"]
            )
        )
    for attendee in (await client.get(f"{base}/attendees", headers=organizer)).json():
        await client.put(
            f"{base}/attendees/{attendee['id']}",
            headers=organizer,
            json={"is_staff": False, "team_id": teams[0]["id"]},
        )

    async def headcounts() -> list[int]:
        return [t["headcount"] for t in (await client.get(f"{base}/teams", headers=organizer)).json()]

    url = f"{base}/attendees/assign-random-teams"
    assert await headcounts() == [5, 0]
    assert (await client.post(url, headers=organizer)).status_code == 200
    assert await headcounts() == [5, 0]  # nobody was left to assign
    assert (await client.post(url, headers=organizer, params={"reshuffle": True})).status_code == 200
    assert sorted(await headcounts()) == [2, 3]

    renamed = await client.put(
        f"/api/v1/teams/{teams[0]['id']}", headers=organizer, json={"name": "Azur", "color": "#00ffff"}
    )
    assert (renamed.json()["name"], renamed.json()["headcount"]) == ("Azur", (await headcounts())[0])


async def test_bulk_update_changes_only_what_is_asked(client, organizer, setup_data):
    base = f"/api/v1/editions/{setup_data['edition_id']}"
    team = (
        await client.post(f"{base}/teams", headers=organizer, json={"name": "Rouge", "color": "#ff0000"})
    ).json()
    ids = [a["id"] for a in (await client.get(f"{base}/attendees", headers=organizer)).json()]

    async def patch(**body):
        return await client.patch(f"{base}/attendees", headers=organizer, json=body)

    def state(response) -> list[tuple]:
        return [(a["is_staff"], a["team_id"]) for a in response.json()]

    nobody = (False, None)
    staffed = await patch(attendee_ids=ids[:2], is_staff=True)
    assert state(staffed) == [(True, None)] * 2 + [nobody] * 3
    assigned = await patch(attendee_ids=[*ids[1:3], "refunded"], team_id=team["id"])
    assert state(assigned) == [(True, None), (True, team["id"]), (False, team["id"]), nobody, nobody]
    removed = await patch(attendee_ids=ids, remove_from_team=True)
    assert state(removed) == [(True, None)] * 2 + [nobody] * 3

    assert (await patch(attendee_ids=ids, team_id=999)).status_code in (400, 422)
    assert (await patch(attendee_ids=ids)).status_code == 422
    assert (await patch(attendee_ids=ids, team_id=team["id"], remove_from_team=True)).status_code == 422
    assert (await patch(attendee_ids=[], is_staff=True)).status_code == 422


async def test_helloasso_sales(client, organizer, treasurer, setup_data):
    events = (await client.get("/api/v1/ticketed-events", headers=organizer)).json()
    assert {e["slug"] for e in events} == {"demo-week-end", "demo-soiree"}
    sales = (
        await client.get(f"/api/v1/editions/{setup_data['edition_id']}/ticket-sales", headers=treasurer)
    ).json()
    assert sales["tickets_sold"] == 5 and sales["values"][-1] == 5
    options = (
        await client.get(f"/api/v1/editions/{setup_data['edition_id']}/option-sales", headers=organizer)
    ).json()
    assert {o["title"]: o["count"] for o in options} == {"Repas du samedi": 4, "T-shirt": 1}
