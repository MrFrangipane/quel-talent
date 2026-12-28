"""Waiting list: invitee states (waiting, offered, cannot come), their routes, and what campaigns do with
them.

Demo tickets (`demo-week-end`): Alice, Bruno and Emma bought their own; Chloé bought hers and David's
(both with chloe@example.org); Félix was refunded."""

import datetime

from app.ticketing.domain.models.invitee import Invitee
from app.ticketing.domain.services.invitee_waitlist import InviteeState, invitee_state, waitlist_positions
from tests.conftest import mjml

T1 = datetime.datetime(2026, 3, 1, 10)
T2 = datetime.datetime(2026, 3, 2, 10)
T3 = datetime.datetime(2026, 3, 3, 10)


def _invitee(invitee_id: int, **dates) -> Invitee:
    return Invitee(1, f"p{invitee_id}@example.org", id=invitee_id, **dates)


# ── Domain ────────────────────────────────────────────────


def test_states_in_order():
    assert invitee_state(_invitee(1), False) == InviteeState.INVITED
    assert invitee_state(_invitee(1, waitlisted_at=T1), False) == InviteeState.WAITLISTED
    assert invitee_state(_invitee(1, waitlisted_at=T1, offered_at=T2), False) == InviteeState.OFFERED
    assert invitee_state(_invitee(1, offered_at=T2, declined_at=T3), False) == InviteeState.DECLINED
    # A ticket wins over the waiting list: buying needs no action.
    assert invitee_state(_invitee(1, waitlisted_at=T1, offered_at=T2), True) == InviteeState.TICKET
    assert invitee_state(_invitee(1, declined_at=T3), True) == InviteeState.TICKET_DECLINED


def test_positions_follow_the_date_joined_then_the_id():
    pairs = [
        (_invitee(3, waitlisted_at=T1), InviteeState.WAITLISTED),
        (_invitee(1, waitlisted_at=T2), InviteeState.OFFERED),
        (_invitee(2, waitlisted_at=T1), InviteeState.WAITLISTED),
        (_invitee(4, waitlisted_at=T1), InviteeState.TICKET),  # bought: off the line
        (_invitee(5, offered_at=T1), InviteeState.OFFERED),  # offered directly: no place in line
    ]
    assert waitlist_positions(pairs) == {2: 1, 3: 2, 1: 3}


def test_joining_keeps_the_first_date_and_takes_back_a_decline():
    invitee = _invitee(1)
    assert invitee.join_waitlist(T1, has_ticket=False)
    assert not invitee.join_waitlist(T2, has_ticket=False) and invitee.waitlisted_at == T1
    invitee.decline(T2)
    assert invitee.join_waitlist(T3, has_ticket=False)
    assert invitee.declined_at is None and invitee.waitlisted_at == T1


def test_a_ticket_holder_does_not_join_the_waiting_list():
    invitee = _invitee(1)
    assert not invitee.join_waitlist(T1, has_ticket=True) and invitee.waitlisted_at is None


def test_leaving_forgets_the_offer_and_rejoining_goes_last():
    invitee = _invitee(1, waitlisted_at=T1, offered_at=T2)
    assert invitee.leave_waitlist()
    assert invitee.waitlisted_at is None and invitee.offered_at is None
    assert not invitee.leave_waitlist()
    invitee.join_waitlist(T3, has_ticket=False)
    assert invitee.waitlisted_at == T3


def test_an_offer_records_the_latest_date():
    invitee = _invitee(1, waitlisted_at=T1)
    invitee.mark_offered(T2)
    invitee.mark_offered(T3)
    assert invitee.offered_at == T3


def test_decline_and_undecline_are_idempotent():
    invitee = _invitee(1)
    assert invitee.decline(T1) and not invitee.decline(T2) and invitee.declined_at == T1
    assert invitee.undecline() and not invitee.undecline()


# ── API ───────────────────────────────────────────────────


async def _setup(client, admin, setup_data) -> dict:
    """Invited: Alice (ticket), Bruno (ticket), Yann, Zoé and Xavier (no ticket)."""
    occurrence_id = setup_data["occurrence_id"]
    base = f"/api/v1/occurrences/{occurrence_id}"
    text = "\n".join(
        [
            "alice@example.org",
            "bruno@example.org",
            "yann@example.org;Yann",
            "zoe@example.org;Zoé",
            "xavier@example.org;Xavier",
        ]
    )
    response = await client.post(f"{base}/invitees/import", headers=admin, json={"text": text, "group": "V1"})
    assert response.status_code == 200, response.text
    template = await client.post(
        "/api/v1/mail-templates",
        headers=admin,
        json={
            "name": "Place",
            "subject": "Place",
            "body_mjml": mjml("<p>{{ first_name }} n°{{ waitlist_position }}</p>"),
        },
    )
    return {"occurrence_id": occurrence_id, "base": base, "template_id": template.json()["id"]}


async def _listing(client, admin, ctx) -> dict[str, dict]:
    response = await client.get(f"{ctx['base']}/invitees", headers=admin)
    assert response.status_code == 200, response.text
    return {i["email"].split("@")[0]: i for i in response.json()["invitees"]}


async def _ids(client, admin, ctx, *names: str) -> list[int]:
    listing = await _listing(client, admin, ctx)
    return [listing[name]["id"] for name in names]


async def _post(client, admin, ctx, path: str, ids: list[int], **extra):
    return await client.post(
        f"{ctx['base']}/invitees/{path}", headers=admin, json={"invitee_ids": ids, **extra}
    )


async def _summary(client, admin, ctx, **filters) -> dict:
    response = await client.post(
        "/api/v1/mail-campaigns/recipients-summary",
        headers=admin,
        json={
            "recipient_filter": {"occurrence_id": ctx["occurrence_id"], **filters},
            "template_id": ctx["template_id"],
        },
    )
    assert response.status_code == 200, response.text
    return response.json()


def _names(summary: dict) -> list[str]:
    return sorted(r["full_name"] for r in summary["recipients"])


async def test_waiting_list_routes(client, admin, setup_data):
    ctx = await _setup(client, admin, setup_data)
    yann, zoe, xavier, alice = await _ids(client, admin, ctx, "yann", "zoe", "xavier", "alice")

    joined = await _post(client, admin, ctx, "waitlist", [zoe, yann, alice])
    assert joined.status_code == 200, joined.text
    assert joined.json() == {"changed": 2}  # Alice has a ticket
    assert (await _post(client, admin, ctx, "waitlist", [zoe, yann])).json() == {"changed": 0}
    await _post(client, admin, ctx, "waitlist", [xavier])

    listing = await _listing(client, admin, ctx)
    assert [(n, listing[n]["state"], listing[n]["waitlist_position"]) for n in ("zoe", "yann", "xavier")] == [
        ("zoe", "waitlisted", 2),  # same request: Yann, imported first, comes first
        ("yann", "waitlisted", 1),
        ("xavier", "waitlisted", 3),
    ]
    assert listing["alice"]["state"] == "ticket" and listing["alice"]["waitlist_position"] is None

    assert (await _post(client, admin, ctx, "offered", [zoe])).json() == {"changed": 1}
    listing = await _listing(client, admin, ctx)
    assert listing["zoe"]["state"] == "offered" and listing["zoe"]["waitlist_position"] == 2
    assert listing["zoe"]["offered_at"] is not None

    assert (await _post(client, admin, ctx, "waitlist/remove", [yann])).json() == {"changed": 1}
    await _post(client, admin, ctx, "waitlist", [yann])
    listing = await _listing(client, admin, ctx)
    assert listing["zoe"]["waitlist_position"] == 1 and listing["xavier"]["waitlist_position"] == 2
    assert listing["yann"]["waitlist_position"] == 3  # rejoined: at the end

    declined = await _post(client, admin, ctx, "declined", [xavier, alice], declined=True)
    assert declined.json() == {"changed": 2}
    listing = await _listing(client, admin, ctx)
    assert listing["xavier"]["state"] == "declined" and listing["xavier"]["waitlist_position"] is None
    assert listing["alice"]["state"] == "ticket_declined"
    assert listing["yann"]["waitlist_position"] == 2
    assert (await _post(client, admin, ctx, "declined", [alice], declined=False)).json() == {"changed": 1}


async def test_waiting_list_routes_refuse_other_ids(client, admin, setup_data):
    ctx = await _setup(client, admin, setup_data)
    (zoe,) = await _ids(client, admin, ctx, "zoe")
    response = await _post(client, admin, ctx, "waitlist", [zoe, 999_999])
    assert response.status_code == 400
    assert (await _listing(client, admin, ctx))["zoe"]["state"] == "invited"  # nothing changed
    assert (await _post(client, admin, ctx, "waitlist", [])).status_code == 422
    unknown = await client.post(
        "/api/v1/occurrences/999999/invitees/waitlist", headers=admin, json={"invitee_ids": [1]}
    )
    assert unknown.status_code == 404


async def test_only_admins_manage_the_waiting_list(client, admin, member, setup_data):
    ctx = await _setup(client, admin, setup_data)
    (zoe,) = await _ids(client, admin, ctx, "zoe")
    for path in ("waitlist", "waitlist/remove", "offered"):
        assert (await _post(client, member, ctx, path, [zoe])).status_code == 403
    assert (await _post(client, member, ctx, "declined", [zoe], declined=True)).status_code == 403


async def test_campaigns_to_the_waiting_list(client, admin, setup_data):
    ctx = await _setup(client, admin, setup_data)
    yann, zoe, xavier = await _ids(client, admin, ctx, "yann", "zoe", "xavier")
    await _post(client, admin, ctx, "waitlist", [zoe])
    await _post(client, admin, ctx, "waitlist", [yann, xavier])
    await _post(client, admin, ctx, "offered", [xavier])

    waiting = await _summary(client, admin, ctx, audience="waitlisted")
    assert _names(waiting) == ["Xavier", "Yann", "Zoé"]

    contacts = await client.get(f"/api/v1/occurrences/{ctx['occurrence_id']}/mail-contacts", headers=admin)
    by_name = {c["full_name"]: c for c in contacts.json()["contacts"]}
    assert (by_name["Zoé"]["state"], by_name["Zoé"]["waitlist_position"]) == ("waitlisted", 1)
    assert by_name["Xavier"]["state"] == "offered"
    assert by_name["David Leroy"]["state"] == "uninvited"

    preview = await client.post(
        "/api/v1/mail-templates/preview",
        headers=admin,
        json={
            "subject": "x",
            "body_mjml": mjml("{{ waitlist_position }}"),
            "occurrence_id": ctx["occurrence_id"],
            "contact_key": f"invitee:{yann}",
        },
    )
    assert preview.status_code == 200, preview.text
    assert preview.json()["errors"] == [] and "2" in preview.json()["text"].splitlines()


async def test_who_cannot_come_receives_nothing(client, admin, setup_data):
    ctx = await _setup(client, admin, setup_data)
    zoe, alice = await _ids(client, admin, ctx, "zoe", "alice")
    await _post(client, admin, ctx, "declined", [zoe, alice], declined=True)

    everyone = await _summary(client, admin, ctx, audience="everyone")
    assert "Zoé" not in _names(everyone) and "Alice Martin" not in _names(everyone)
    assert everyone["excluded_declined"] == 2
    holders = await _summary(client, admin, ctx)
    assert holders["excluded_declined"] == 1  # Alice


async def test_a_selection_of_contacts(client, admin, setup_data):
    ctx = await _setup(client, admin, setup_data)
    yann, zoe = await _ids(client, admin, ctx, "yann", "zoe")
    people = (await client.get(f"{ctx['base']}/attendees", headers=admin)).json()
    david = next(p for p in people if p["name"] == "David")
    keys = [f"invitee:{yann}", f"invitee:{zoe}", f"attendee:{david['id']}"]

    chosen = await _summary(client, admin, ctx, audience="everyone", contact_keys=keys)
    assert _names(chosen) == ["David Leroy", "Yann", "Zoé"]
    narrowed = await _summary(client, admin, ctx, audience="invited_without_ticket", contact_keys=keys)
    assert _names(narrowed) == ["Yann", "Zoé"]  # the audience still applies

    created = await client.post(
        "/api/v1/mail-campaigns",
        headers=admin,
        json={
            "recipient_filter": {
                "occurrence_id": ctx["occurrence_id"],
                "audience": "everyone",
                "contact_keys": keys,
            },
            "template_id": ctx["template_id"],
            "expected_recipient_count": 3,
            "client_request_id": "selection-1",
        },
    )
    assert created.status_code == 201, created.text
    assert created.json()["recipient_filter"]["contact_keys"] == sorted(keys)
    # A follow-up keeps the selection: nobody else, and the three already have it.
    follow_up = await client.post(
        f"/api/v1/mail-campaigns/{created.json()['id']}/follow-up/summary", headers=admin
    )
    assert follow_up.status_code == 200, follow_up.text
    assert follow_up.json()["recipient_count"] == 0 and follow_up.json()["excluded_already_received"] == 3


async def test_status_filter_of_the_invite_list(client, admin, setup_data):
    """`states` picks contacts as the invite list's status chips do, and travels with the campaign."""
    ctx = await _setup(client, admin, setup_data)
    yann, zoe, xavier = await _ids(client, admin, ctx, "yann", "zoe", "xavier")
    await _post(client, admin, ctx, "waitlist", [zoe, yann])
    await _post(client, admin, ctx, "offered", [xavier])
    contacts = await client.get(f"/api/v1/occurrences/{ctx['occurrence_id']}/mail-contacts", headers=admin)
    uninvited_names = set()
    for contact in contacts.json()["contacts"]:
        assert "team_id" in contact and isinstance(contact["options"], list)
        if contact["state"] == "uninvited":
            uninvited_names.add(contact["full_name"])

    uninvited = await _summary(client, admin, ctx, audience="everyone", states=["uninvited"])
    assert uninvited_names and set(_names(uninvited)) == uninvited_names
    waiting = await _summary(client, admin, ctx, audience="everyone", states=["waitlisted", "offered"])
    assert _names(waiting) == ["Xavier", "Yann", "Zoé"]

    created = await client.post(
        "/api/v1/mail-campaigns",
        headers=admin,
        json={
            "recipient_filter": {
                "occurrence_id": ctx["occurrence_id"],
                "audience": "everyone",
                "states": ["waitlisted", "offered"],
            },
            "template_id": ctx["template_id"],
            "expected_recipient_count": waiting["recipient_count"],
            "client_request_id": "states-1",
        },
    )
    assert created.status_code == 201, created.text
    assert created.json()["recipient_filter"]["states"] == ["offered", "waitlisted"]


async def test_a_selected_holder_stays_selected_once_invited(client, admin, setup_data):
    """Selected as `attendee:<id>`, then invited: the invitee who is that ticket holder is still in."""
    ctx = await _setup(client, admin, setup_data)
    people = (await client.get(f"{ctx['base']}/attendees", headers=admin)).json()
    emma = next(p for p in people if p["name"] == "Emma")
    await client.post(
        f"{ctx['base']}/invitees/import", headers=admin, json={"text": "emma@example.org", "group": "V2"}
    )
    chosen = await _summary(client, admin, ctx, audience="everyone", contact_keys=[f"attendee:{emma['id']}"])
    assert _names(chosen) == ["Emma Moreau"]
