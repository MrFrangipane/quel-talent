import random
from datetime import date, datetime

import pytest

from app.shared.domain.models.ticketing import TicketedEvent, TicketOption, TicketPayment, TicketPaymentState
from app.ticketing.domain.models.attendee import AttendeeAssignment
from app.ticketing.domain.services.sales_statistics import compute_ticket_sales, merge_ticket_sales
from app.ticketing.domain.services.team_assignment import TeamAssignmentError, assign_random_teams


def test_random_teams_are_balanced_per_group():
    people = [AttendeeAssignment(f"a{i}", 1, is_staff=i < 3) for i in range(10)]
    assign_random_teams(people, [1, 2, 3], random.Random(1))
    non_staff = [p.team_id for p in people if not p.is_staff]
    assert sorted(non_staff.count(t) for t in (1, 2, 3)) == [2, 2, 3]
    staff = [p.team_id for p in people if p.is_staff]
    assert sorted(staff) == [1, 2, 3]


def test_random_teams_refuse_overfilled_teams():
    people = [AttendeeAssignment(f"a{i}", 1, team_id=1 if i < 3 else None) for i in range(4)]
    with pytest.raises(TeamAssignmentError):
        assign_random_teams(people, [1, 2])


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


async def test_attendees_teams_and_csv(client, member, treasurer, setup_data):
    occurrence_id = setup_data["occurrence_id"]
    attendees = (await client.get(f"/api/v1/occurrences/{occurrence_id}/attendees", headers=member)).json()
    assert len(attendees) == 5  # the refunded ticket is excluded
    assert all(a["team_id"] is None and not a["is_staff"] for a in attendees)

    red = (
        await client.post(
            f"/api/v1/occurrences/{occurrence_id}/teams",
            headers=member,
            json={"name": "Rouge", "color": "#ff0000"},
        )
    ).json()
    blue = (
        await client.post(
            f"/api/v1/occurrences/{occurrence_id}/teams",
            headers=member,
            json={"name": "Bleue", "color": "0000ff"},
        )
    ).json()
    assert blue["color"] == "#0000ff"

    staff = attendees[0]
    response = await client.put(
        f"/api/v1/occurrences/{occurrence_id}/attendees/{staff['id']}",
        headers=member,
        json={"is_staff": True, "team_id": red["id"]},
    )
    assert response.json()["is_staff"] is True

    assigned = (
        await client.post(
            f"/api/v1/occurrences/{occurrence_id}/attendees/assign-random-teams", headers=member
        )
    ).json()
    assert all(a["team_id"] in (red["id"], blue["id"]) for a in assigned)
    teams = (await client.get(f"/api/v1/occurrences/{occurrence_id}/teams", headers=member)).json()
    assert sum(t["headcount"] for t in teams) == 5

    csv = await client.get(f"/api/v1/occurrences/{occurrence_id}/attendees/csv", headers=treasurer)
    assert (
        csv.status_code == 200 and csv.text.splitlines()[0] == "email,name,surname,is_staff,team,paid_options"
    )
    assert "Festival-2026-participants.csv" in csv.headers["content-disposition"]

    assert (await client.delete(f"/api/v1/teams/{red['id']}", headers=member)).status_code == 204
    attendees = (await client.get(f"/api/v1/occurrences/{occurrence_id}/attendees", headers=member)).json()
    assert red["id"] not in [a["team_id"] for a in attendees]


async def test_helloasso_sales(client, member, treasurer, setup_data):
    events = (await client.get("/api/v1/helloasso/events", headers=member)).json()
    assert {e["slug"] for e in events} == {"demo-week-end", "demo-soiree"}
    sales = (
        await client.get(f"/api/v1/occurrences/{setup_data['occurrence_id']}/ticket-sales", headers=treasurer)
    ).json()
    assert sales["tickets_sold"] == 5 and sales["values"][-1] == 5
    options = (
        await client.get(f"/api/v1/occurrences/{setup_data['occurrence_id']}/option-sales", headers=member)
    ).json()
    assert {o["title"]: o["count"] for o in options} == {"Repas du samedi": 4, "T-shirt": 1}
