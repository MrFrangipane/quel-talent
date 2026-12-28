"""Campaigns to contacts: invitees (with or without a ticket) and ticket holders nobody invited, passes that
leave out who already received a series, and unsubscribed emails.

Demo tickets (`demo-week-end`): Alice, Bruno and Emma bought their own; Chloé bought hers and David's
(both with chloe@example.org); Félix was refunded."""

from sqlalchemy import select, update

from app.mailing.infrastructure.persistence.sqlalchemy_mailing_orm import MailDeliveryORM, MailSuppressionORM
from tests.conftest import mjml

TEMPLATE = {
    "name": "Infos",
    "subject": "{{ event.name }}",
    "body_mjml": mjml(
        "<p>Salut {{ first_name }}, {% if has_ticket %}merci{% else %}{{ ticket_url }}{% endif %}"
        "{% if team %} ({{ team.name }}){% endif %}.</p>"
    ),
}


async def _setup(client, admin, setup_data) -> dict:
    """Alice (team Rouge), Chloé and Zoé (no ticket) invited in "Vague 1"; Bruno, David, Emma not invited."""
    occurrence_id = setup_data["occurrence_id"]
    base = f"/api/v1/occurrences/{occurrence_id}"
    red = (
        await client.post(f"{base}/teams", headers=admin, json={"name": "Rouge", "color": "#ff0000"})
    ).json()
    people = {a["name"]: a for a in (await client.get(f"{base}/attendees", headers=admin)).json()}
    await client.put(
        f"{base}/attendees/{people['Alice']['id']}",
        headers=admin,
        json={"is_staff": False, "team_id": red["id"]},
    )
    await _invite(
        client, admin, occurrence_id, "alice@example.org\nchloe@example.org;Chloé;Petit\nzoe@example.org;Zoé"
    )
    template = (await client.post("/api/v1/mail-templates", headers=admin, json=TEMPLATE)).json()
    invitees = (await client.get(f"{base}/invitees", headers=admin)).json()["invitees"]
    return {
        "occurrence_id": occurrence_id,
        "template_id": template["id"],
        "people": people,
        "invitees": {i["email"].split("@")[0]: i for i in invitees},
        "red": red["id"],
    }


async def _invite(client, admin, occurrence_id: int, text: str, group: str = "Vague 1"):
    response = await client.post(
        f"/api/v1/occurrences/{occurrence_id}/invitees/import",
        headers=admin,
        json={"text": text, "group": group},
    )
    assert response.status_code == 200, response.text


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


async def _create(client, admin, ctx, expected: int, request_id: str, **filters) -> dict:
    response = await client.post(
        "/api/v1/mail-campaigns",
        headers=admin,
        json={
            "recipient_filter": {"occurrence_id": ctx["occurrence_id"], **filters},
            "template_id": ctx["template_id"],
            "expected_recipient_count": expected,
            "client_request_id": request_id,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _names(summary: dict) -> list[str]:
    return sorted(r["full_name"] for r in summary["recipients"])


async def test_everyone_is_invitees_and_uninvited_holders(client, admin, setup_data):
    ctx = await _setup(client, admin, setup_data)
    summary = await _summary(client, admin, ctx, audience="everyone")
    by_name = {r["full_name"]: r for r in summary["recipients"]}
    assert sorted(by_name) == [
        "Alice Martin",
        "Bruno Durand",
        "Chloé Petit",
        "David Leroy",
        "Emma Moreau",
        "Zoé",
    ]

    alice = by_name["Alice Martin"]  # invited with her email only: names come from her ticket
    assert alice["contact_key"] == f"invitee:{ctx['invitees']['alice']['id']}"
    assert alice["has_ticket"] and alice["team_name"] == "Rouge" and alice["group"] == "Vague 1"
    zoe = by_name["Zoé"]
    assert zoe["contact_key"] == f"invitee:{ctx['invitees']['zoe']['id']}"
    assert not zoe["has_ticket"] and zoe["team_name"] is None
    david = by_name["David Leroy"]  # Chloé's friend: a contact of his own, on her email
    assert david["contact_key"] == f"attendee:{ctx['people']['David']['id']}" and david["group"] == ""
    assert david["email"] == "chloe@example.org"


async def test_audiences_and_groups(client, admin, setup_data):
    ctx = await _setup(client, admin, setup_data)
    await _invite(client, admin, ctx["occurrence_id"], "yann@example.org;Yann", group="Ajouts")

    holders = await _summary(client, admin, ctx)  # the default, as before invite lists
    assert _names(holders) == ["Alice Martin", "Bruno Durand", "Chloé Petit", "David Leroy", "Emma Moreau"]
    without_ticket = await _summary(client, admin, ctx, audience="invited_without_ticket")
    assert _names(without_ticket) == ["Yann", "Zoé"]
    invited = await _summary(client, admin, ctx, audience="invited", groups=["Vague 1"])
    assert _names(invited) == ["Alice Martin", "Chloé Petit", "Zoé"]
    in_red = await _summary(client, admin, ctx, audience="everyone", team_ids=[ctx["red"]])
    assert _names(in_red) == ["Alice Martin"]  # team criteria keep only ticket holders


async def test_an_invitee_without_ticket_gets_the_ticket_link(client, admin, setup_data, session_factory):
    ctx = await _setup(client, admin, setup_data)
    zoe_key = f"invitee:{ctx['invitees']['zoe']['id']}"
    preview = (
        await client.post(
            "/api/v1/mail-templates/preview",
            headers=admin,
            json={**TEMPLATE, "occurrence_id": ctx["occurrence_id"], "contact_key": zoe_key},
        )
    ).json()
    assert preview["recipient"]["contact_key"] == zoe_key
    assert "Salut Zoé, https://www.helloasso.com/." in preview["text"]

    campaign = await _create(client, admin, ctx, 1, "request-zoe-1", audience="invited_without_ticket")
    async with session_factory() as session:
        [delivery] = (
            await session.execute(
                select(MailDeliveryORM).where(MailDeliveryORM.campaign_id == campaign["id"])
            )
        ).scalars()
    assert (delivery.contact_key, delivery.attendee_id) == (zoe_key, None)
    assert delivery.invitee_id == ctx["invitees"]["zoe"]["id"] and delivery.email == "zoe@example.org"


async def test_a_new_pass_leaves_out_who_received_the_series(client, admin, setup_data, session_factory):
    ctx = await _setup(client, admin, setup_data)
    first = await _create(client, admin, ctx, 6, "request-pass-1", audience="everyone")
    assert first["series_id"] == first["id"]
    async with session_factory() as session, session.begin():
        for name, status in (("Bruno Durand", "failed"), ("Emma Moreau", "cancelled"), ("Zoé", "sent")):
            await session.execute(
                update(MailDeliveryORM)
                .where(MailDeliveryORM.campaign_id == first["id"], MailDeliveryORM.full_name == name)
                .values(status=status)
            )
    await _invite(client, admin, ctx["occurrence_id"], "yann@example.org;Yann")

    again = await _summary(client, admin, ctx, audience="everyone", not_received_series=[first["series_id"]])
    # Sent, queued or being sent count as received; failed and cancelled do not; Yann is new.
    assert _names(again) == ["Bruno Durand", "Emma Moreau", "Yann"]
    assert again["excluded_already_received"] == 4


async def test_a_holder_invited_after_a_campaign_is_not_sent_it_again(client, admin, setup_data):
    ctx = await _setup(client, admin, setup_data)
    first = await _create(client, admin, ctx, 5, "request-holders-1")
    await _invite(client, admin, ctx["occurrence_id"], "emma@example.org;Emma;Moreau")

    again = await _summary(client, admin, ctx, not_received_series=[first["series_id"]])
    assert again["recipient_count"] == 0 and again["excluded_already_received"] == 5


async def test_unsubscribed_emails_are_left_out(client, admin, setup_data, session_factory):
    ctx = await _setup(client, admin, setup_data)
    async with session_factory() as session, session.begin():
        session.add(MailSuppressionORM(email="chloe@example.org", reason="admin"))

    summary = await _summary(client, admin, ctx)
    assert _names(summary) == ["Alice Martin", "Bruno Durand", "Emma Moreau"]  # Chloé and David share it
    assert summary["excluded_unsubscribed"] == 2
    campaign = await _create(client, admin, ctx, 3, "request-unsub-1")
    assert campaign["counts"]["total"] == 3


# ── Passes ────────────────────────────────────────────────


async def _follow_up(client, admin, campaign_id: int, expected: int, request_id: str):
    return await client.post(
        f"/api/v1/mail-campaigns/{campaign_id}/follow-up",
        headers=admin,
        json={"expected_recipient_count": expected, "client_request_id": request_id},
    )


async def _follow_up_summary(client, admin, campaign_id: int):
    return await client.post(f"/api/v1/mail-campaigns/{campaign_id}/follow-up/summary", headers=admin)


async def _set_status(session_factory, campaign_id: int, full_name: str, status: str):
    async with session_factory() as session, session.begin():
        await session.execute(
            update(MailDeliveryORM)
            .where(MailDeliveryORM.campaign_id == campaign_id, MailDeliveryORM.full_name == full_name)
            .values(status=status)
        )


async def test_a_follow_up_sends_to_who_has_not_received_the_series(
    client, admin, setup_data, session_factory
):
    ctx = await _setup(client, admin, setup_data)
    first = await _create(client, admin, ctx, 6, "request-series-1", audience="everyone")
    await _set_status(session_factory, first["id"], "Bruno Durand", "failed")
    await _invite(client, admin, ctx["occurrence_id"], "yann@example.org;Yann")

    summary = (await _follow_up_summary(client, admin, first["id"])).json()
    assert _names(summary) == ["Bruno Durand", "Yann"] and summary["excluded_already_received"] == 5

    response = await _follow_up(client, admin, first["id"], 2, "request-series-2")
    assert response.status_code == 201, response.text
    second = response.json()
    assert (second["series_id"], second["pass_number"]) == (first["id"], 2)
    assert second["recipient_filter"]["audience"] == "everyone"
    assert second["recipient_filter"]["not_received_series"] == [first["id"]]
    again = await _follow_up(client, admin, first["id"], 2, "request-series-2")  # the same form twice
    assert again.json()["id"] == second["id"]

    # Queued emails count as received: a second admin confirming the same count finds nobody left.
    assert (await _follow_up_summary(client, admin, second["id"])).json()["recipient_count"] == 0
    late = await _follow_up(client, admin, first["id"], 2, "request-series-3")
    assert late.status_code == 400 and late.json()["detail"] == "Aucun destinataire"

    campaigns = {c["id"]: c for c in (await client.get("/api/v1/mail-campaigns", headers=admin)).json()}
    assert campaigns[first["id"]]["pass_number"] == 1 and campaigns[second["id"]]["pass_number"] == 2
    detail = (await client.get(f"/api/v1/mail-campaigns/{second['id']}", headers=admin)).json()
    assert detail["pass_number"] == 2


async def test_an_invitee_who_bought_between_passes_is_not_sent_it_again(client, admin, setup_data):
    ctx = await _setup(client, admin, setup_data)
    first = await _create(client, admin, ctx, 1, "request-bought-1", audience="invited_without_ticket")
    emma = ctx["people"]["Emma"]["id"]  # Zoé bought under Emma's name: an admin links them
    linked = await client.put(
        f"/api/v1/invitees/{ctx['invitees']['zoe']['id']}/link", headers=admin, json={"attendee_id": emma}
    )
    assert linked.status_code == 200, linked.text

    holders = await _summary(client, admin, ctx, not_received_series=[first["series_id"]])
    assert "Zoé" not in _names(holders) and holders["excluded_already_received"] == 1


async def test_a_follow_up_needs_its_template(client, admin, setup_data):
    ctx = await _setup(client, admin, setup_data)
    first = await _create(client, admin, ctx, 5, "request-template-1")
    await client.delete(f"/api/v1/mail-templates/{ctx['template_id']}", headers=admin)

    assert (await _follow_up_summary(client, admin, first["id"])).status_code == 400
    assert (await _follow_up(client, admin, first["id"], 1, "request-template-2")).status_code == 400
    assert (await _follow_up_summary(client, admin, 999)).status_code == 404


# ── Series and contacts ───────────────────────────────────


async def test_contacts_show_what_each_person_received(client, admin, setup_data, session_factory):
    ctx = await _setup(client, admin, setup_data)
    first = await _create(client, admin, ctx, 6, "request-contacts-1", audience="everyone")
    await _set_status(session_factory, first["id"], "Bruno Durand", "failed")
    await _set_status(session_factory, first["id"], "Alice Martin", "sent")
    await _invite(client, admin, ctx["occurrence_id"], "yann@example.org;Yann")
    second = (await _follow_up(client, admin, first["id"], 2, "request-contacts-2")).json()
    other = await _create(client, admin, ctx, 4, "request-contacts-3", audience="invited", groups=["Vague 1"])
    async with session_factory() as session, session.begin():
        session.add(MailSuppressionORM(email="yann@example.org", reason="admin"))

    series = (
        await client.get(f"/api/v1/occurrences/{ctx['occurrence_id']}/mail-series", headers=admin)
    ).json()
    assert [(s["id"], s["pass_count"]) for s in series] == [(other["id"], 1), (first["id"], 2)]
    assert second["series_id"] == first["id"]

    response = await client.get(f"/api/v1/occurrences/{ctx['occurrence_id']}/mail-contacts", headers=admin)
    assert response.status_code == 200, response.text
    body = response.json()
    assert [s["id"] for s in body["series"]] == [other["id"], first["id"]]
    contacts = {c["full_name"]: c for c in body["contacts"]}

    def statuses(name: str) -> dict[int, str]:
        return {s["series_id"]: s["status"] for s in contacts[name]["series"]}

    assert statuses("Alice Martin") == {first["id"]: "sent", other["id"]: "queued"}
    assert statuses("Bruno Durand") == {first["id"]: "queued"}  # failed, then queued in pass 2
    assert statuses("Yann") == {first["id"]: "queued", other["id"]: "queued"}
    assert contacts["Yann"]["unsubscribed"] and not contacts["Bruno Durand"]["unsubscribed"]
    zoe = contacts["Zoé"]
    assert zoe["invitee_id"] == ctx["invitees"]["zoe"]["id"] and zoe["attendee_id"] is None
    assert zoe["is_invited"] and not zoe["has_ticket"] and zoe["group"] == "Vague 1"
    bruno = contacts["Bruno Durand"]
    assert not bruno["is_invited"] and bruno["attendee_id"] == ctx["people"]["Bruno"]["id"]


async def test_contacts_of_an_unknown_occurrence(client, admin):
    assert (await client.get("/api/v1/occurrences/999/mail-contacts", headers=admin)).status_code == 404
    assert (await client.get("/api/v1/occurrences/999/mail-series", headers=admin)).json() == []


async def test_only_admins_see_contacts_and_send_follow_ups(client, member, setup_data):
    occurrence_id = setup_data["occurrence_id"]
    assert (
        await client.get(f"/api/v1/occurrences/{occurrence_id}/mail-contacts", headers=member)
    ).status_code == 403
    assert (await _follow_up_summary(client, member, 1)).status_code == 403
