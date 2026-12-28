"""Invite lists: pasted import, matching with HelloAsso tickets, admin routes.

Demo tickets (`demo-week-end`): Alice, Bruno and Emma bought their own; Chloé bought hers and David's
(both with chloe@example.org); Félix was refunded."""

import datetime

from app.ticketing.domain.models.attendee import Attendee
from app.ticketing.domain.models.invitee import Invitee
from app.ticketing.domain.services.invitee_import import MAX_LINES, parse_invitees
from app.ticketing.domain.services.invitee_matching import CheckReason, match_invitees, same_name

# ── Pasted list ───────────────────────────────────────────


def test_import_reads_the_usual_shapes():
    parsed = parse_invitees(
        "Email;Prénom;Nom\n"
        "alice@example.org\n"
        " BOB@Example.org ; Bob ; Dupont \n"
        "\n"
        "Chloé,Petit,chloe@example.org\n"
        '"dan@example.org"\t"Dan"\t"Le Gall"\n'
        "Zoé Lefèvre <zoe@example.org>\n"
    )
    assert [(r.email, r.first_name, r.last_name) for r in parsed.rows] == [
        ("alice@example.org", "", ""),
        ("bob@example.org", "Bob", "Dupont"),
        ("chloe@example.org", "Chloé", "Petit"),
        ("dan@example.org", "Dan", "Le Gall"),
        ("zoe@example.org", "Zoé", "Lefèvre"),
    ]
    assert parsed.rejected == []


def test_import_rejects_bad_lines_and_duplicates():
    parsed = parse_invitees("alice@example.org\npas un email\nalice@EXAMPLE.org\nbob@localhost\n")
    assert [r.email for r in parsed.rows] == ["alice@example.org"]
    assert [(r.line, r.text, r.reason) for r in parsed.rejected] == [
        (2, "pas un email", "pas d'adresse email"),
        (3, "alice@EXAMPLE.org", "doublon dans la liste"),
        (4, "bob@localhost", "adresse invalide"),
    ]


def test_import_header_is_only_the_first_line():
    parsed = parse_invitees("\n\nprenom;nom;email\nalice@example.org\n")
    assert [r.email for r in parsed.rows] == ["alice@example.org"] and parsed.rejected == []


def test_import_is_limited():
    parsed = parse_invitees("\n".join(f"p{i}@example.org" for i in range(MAX_LINES + 3)))
    assert len(parsed.rows) == MAX_LINES
    assert parsed.rejected[0].reason == f"liste limitée à {MAX_LINES} lignes"


# ── Matching ──────────────────────────────────────────────


def _ticket(attendee_id: str, name: str, surname: str, email: str, team_id: int | None = None) -> Attendee:
    return Attendee(attendee_id, email, name, surname, [], False, team_id, 1)


ALICE = _ticket("a", "Alice", "Martin", "alice@example.org", team_id=1)
CHLOE = _ticket("c", "Chloé", "Petit", "chloe@example.org")
DAVID = _ticket("d", "David", "Leroy", "chloe@example.org")
EMMA = _ticket("e", "Emma", "Moreau", "emma@example.org")
TICKETS = [ALICE, CHLOE, DAVID, EMMA]


def _invitee(
    invitee_id: int, email: str, first: str = "", last: str = "", link: str | None = None
) -> Invitee:
    return Invitee(1, email, first, last, linked_attendee_id=link, id=invitee_id)


def test_names_compare_without_case_or_accents():
    assert same_name("CHLOE", " petit", "Chloé", "Petit")
    assert not same_name("Chloé", "Petit", "David", "Leroy")


def test_one_ticket_bought_with_the_email_is_the_person():
    matching = match_invitees([_invitee(1, "Alice@Example.org ")], TICKETS)
    [match] = matching.invitees
    assert match.has_ticket and match.person == ALICE and match.tickets == [ALICE]
    assert not match.is_linked_by_hand
    assert ALICE not in matching.uninvited


def test_a_group_buyer_is_told_apart_by_name():
    matching = match_invitees([_invitee(1, "chloe@example.org", "chloe", "PETIT")], TICKETS)
    [match] = matching.invitees
    assert match.person == CHLOE and match.tickets == [CHLOE, DAVID]
    assert DAVID in matching.uninvited and matching.buyer_by_attendee["d"] == 1


def test_a_group_buyer_with_another_name_has_tickets_but_no_person():
    matching = match_invitees([_invitee(1, "chloe@example.org", "Coco")], TICKETS)
    [match] = matching.invitees
    assert match.has_ticket and match.person is None and match.tickets == [CHLOE, DAVID]
    assert CHLOE in matching.uninvited and DAVID in matching.uninvited


def test_an_invitee_without_ticket():
    [match] = match_invitees([_invitee(1, "zoe@example.org", "Zoé")], TICKETS).invitees
    assert not match.has_ticket and match.person is None and match.tickets == []


def test_a_link_by_hand_wins_and_is_not_matched_again():
    zoe = _invitee(1, "zoe@example.org", "Zoé", link="e")  # bought with Emma's email
    emma = _invitee(2, "emma@example.org", "Emma", "Moreau")
    matching = match_invitees([zoe, emma], TICKETS)
    zoe_match, emma_match = matching.invitees
    assert zoe_match.person == EMMA and zoe_match.has_ticket and zoe_match.is_linked_by_hand
    assert emma_match.has_ticket and emma_match.person is None  # Emma's ticket is Zoé's person
    assert EMMA not in matching.uninvited


def test_a_buyer_of_several_tickets_is_asked_which_is_theirs():
    invitee = _invitee(1, "chloe@example.org", "Zoé", "Autre")
    [check] = match_invitees([invitee], TICKETS).checks()
    assert (check.invitee, check.reason, check.candidates) == (
        invitee,
        CheckReason.BOUGHT_SEVERAL,
        [CHLOE, DAVID],
    )
    invitee.is_not(["c", "d"])
    assert match_invitees([invitee], TICKETS).checks() == []


def test_a_namesake_with_a_ticket_is_asked_about_and_never_matched_alone():
    david = _invitee(1, "david@example.org", "david", "LEROY")
    matching = match_invitees([david, _invitee(2, "chloe@example.org", "Chloé", "Petit")], TICKETS)
    assert matching.invitees[0].person is None
    [check] = matching.checks()
    assert (check.invitee, check.reason, check.candidates) == (david, CheckReason.SAME_NAME, [DAVID])
    david.declined_at = datetime.datetime(2026, 1, 1)
    assert match_invitees([david], TICKETS).checks() == []


def test_the_last_ticket_left_of_several_is_asked_about():
    zoe, david = _invitee(1, "chloe@example.org", "Zoé", "Autre"), _invitee(2, "d@example.org", link="d")
    matching = match_invitees([zoe, david], TICKETS)
    assert matching.invitees[0].person is None and matching.invitees[1].person == DAVID
    assert [check.candidates for check in matching.checks()] == [[CHLOE]]


def test_nothing_to_check_without_a_name_or_once_linked():
    assert match_invitees([_invitee(1, "nora@example.org")], TICKETS).checks() == []
    assert match_invitees([_invitee(1, "d@example.org", "David", "Leroy", "d")], TICKETS).checks() == []


def test_a_link_to_a_ticket_that_is_gone_is_ignored():
    [match] = match_invitees([_invitee(1, "zoe@example.org", link="refunded")], TICKETS).invitees
    assert not match.has_ticket and match.person is None


# ── API ───────────────────────────────────────────────────


async def _import(client, admin, occurrence_id: int, text: str, group: str = ""):
    return await client.post(
        f"/api/v1/occurrences/{occurrence_id}/invitees/import",
        headers=admin,
        json={"text": text, "group": group},
    )


async def _invitees(client, admin, occurrence_id: int) -> dict:
    response = await client.get(f"/api/v1/occurrences/{occurrence_id}/invitees", headers=admin)
    assert response.status_code == 200, response.text
    return response.json()


def _by_email(listing: dict) -> dict[str, dict]:
    return {invitee["email"]: invitee for invitee in listing["invitees"]}


async def test_import_adds_new_people_only(client, admin, setup_data):
    occurrence_id = setup_data["occurrence_id"]
    first = await _import(client, admin, occurrence_id, "alice@example.org;Alice;Martin\n", " Vague 1 ")
    assert first.json() == {"added": 1, "already_invited": 0, "rejected": []}

    second = await _import(
        client,
        admin,
        occurrence_id,
        "email\nALICE@example.org;Autre;Nom\nzoe@example.org\nzoe@example.org\nx",
    )
    assert second.status_code == 200, second.text
    assert second.json() == {
        "added": 1,
        "already_invited": 1,
        "rejected": [
            {"line": 4, "text": "zoe@example.org", "reason": "doublon dans la liste"},
            {"line": 5, "text": "x", "reason": "pas d'adresse email"},
        ],
    }
    invitees = _by_email(await _invitees(client, admin, occurrence_id))
    assert invitees["alice@example.org"]["first_name"] == "Alice"  # left unchanged
    assert invitees["alice@example.org"]["group"] == "Vague 1"
    assert invitees["alice@example.org"]["added_by_email"] == "admin@quel-talent.local"


async def test_list_shows_tickets_and_uninvited_holders(client, admin, setup_data):
    occurrence_id = setup_data["occurrence_id"]
    await _import(client, admin, occurrence_id, "alice@example.org\nchloe@example.org;Chloé;Petit", "Vague 1")
    await _import(client, admin, occurrence_id, "zoe@example.org;Zoé;Lefèvre", "Ajouts")

    listing = await _invitees(client, admin, occurrence_id)
    invitees = _by_email(listing)
    alice, chloe, zoe = (invitees[f"{name}@example.org"] for name in ("alice", "chloe", "zoe"))
    assert alice["has_ticket"] and alice["person_attendee_id"] == alice["tickets"][0]["attendee_id"]
    assert alice["tickets"][0]["full_name"] == "Alice Martin"
    assert chloe["has_ticket"] and [t["full_name"] for t in chloe["tickets"]] == [
        "Chloé Petit",
        "David Leroy",
    ]
    assert chloe["person_attendee_id"] == chloe["tickets"][0]["attendee_id"]
    assert not zoe["has_ticket"] and zoe["person_attendee_id"] is None and zoe["tickets"] == []
    uninvited = {holder["full_name"]: holder for holder in listing["uninvited_holders"]}
    assert set(uninvited) == {"Bruno Durand", "David Leroy", "Emma Moreau"}
    assert uninvited["David Leroy"]["bought_by_invitee_id"] == chloe["id"]
    assert uninvited["Bruno Durand"]["bought_by_invitee_id"] is None
    assert listing["groups"] == ["Ajouts", "Vague 1"]


async def test_update_an_invitee(client, admin, setup_data):
    occurrence_id = setup_data["occurrence_id"]
    await _import(client, admin, occurrence_id, "alice@example.org\nzoe@example.org", group="Staff")
    zoe = _by_email(await _invitees(client, admin, occurrence_id))["zoe@example.org"]

    def update(body: dict):
        payload = {"email": "zoe@example.org", "first_name": "", "last_name": "", **body}
        return client.put(f"/api/v1/invitees/{zoe['id']}", headers=admin, json=payload)

    assert (await update({"email": "ALICE@example.org "})).status_code == 409
    assert (await update({"email": "zoe@"})).status_code == 400
    response = await update({"email": " Emma@Example.org", "first_name": " Emma "})
    assert response.status_code == 200, response.text
    body = response.json()
    # The group is changed on its own (`set_group`): it stays.
    assert (body["email"], body["first_name"], body["group"]) == ("emma@example.org", "Emma", "Staff")
    assert body["has_ticket"] and body["tickets"][0]["full_name"] == "Emma Moreau"
    missing = await client.put("/api/v1/invitees/999", headers=admin, json={"email": "a@b.fr"})
    assert missing.status_code == 404


async def test_link_an_invitee_to_a_ticket(client, admin, setup_data):
    occurrence_id = setup_data["occurrence_id"]
    await _import(client, admin, occurrence_id, "zoe@example.org;Zoé\nchloe@example.org;Coco")
    listing = await _invitees(client, admin, occurrence_id)
    invitees = _by_email(listing)
    emma = next(h for h in listing["uninvited_holders"] if h["full_name"] == "Emma Moreau")

    def link(invitee: dict, attendee_id: str | None):
        return client.put(
            f"/api/v1/invitees/{invitee['id']}/link", headers=admin, json={"attendee_id": attendee_id}
        )

    assert (await link(invitees["zoe@example.org"], "not-a-ticket")).status_code == 400
    response = await link(invitees["zoe@example.org"], emma["attendee_id"])
    assert response.status_code == 200, response.text
    assert response.json()["linked_by_hand"] and response.json()["person_attendee_id"] == emma["attendee_id"]
    taken = await link(invitees["chloe@example.org"], emma["attendee_id"])
    assert taken.status_code == 409 and "Zoé" in taken.json()["detail"]

    listing = await _invitees(client, admin, occurrence_id)
    assert "Emma Moreau" not in {h["full_name"] for h in listing["uninvited_holders"]}
    unlinked = await link(invitees["zoe@example.org"], None)
    assert unlinked.json()["has_ticket"] is False and unlinked.json()["linked_by_hand"] is False


async def test_invite_ticket_holders(client, admin, setup_data):
    """Chloé bought her ticket and David's with her email: only the first of the two joins the list."""
    occurrence_id = setup_data["occurrence_id"]
    await _import(client, admin, occurrence_id, "alice@example.org")
    holders = {
        h["full_name"]: h["attendee_id"]
        for h in (await _invitees(client, admin, occurrence_id))["uninvited_holders"]
    }
    assert set(holders) == {"Bruno Durand", "Chloé Petit", "David Leroy", "Emma Moreau"}

    ids = [holders[name] for name in ("Chloé Petit", "David Leroy", "Bruno Durand")]
    response = await client.post(
        f"/api/v1/occurrences/{occurrence_id}/invitees/from-holders",
        headers=admin,
        json={"attendee_ids": [*ids, "not-a-ticket"], "group": " Billetterie "},
    )
    assert response.status_code == 200, response.text
    assert response.json() == {"added": 2, "skipped": 2}

    listing = await _invitees(client, admin, occurrence_id)
    invitees = _by_email(listing)
    chloe, bruno = invitees["chloe@example.org"], invitees["bruno@example.org"]
    assert (chloe["first_name"], chloe["last_name"], chloe["group"]) == ("Chloé", "Petit", "Billetterie")
    assert chloe["linked_by_hand"] and chloe["person_attendee_id"] == holders["Chloé Petit"]
    assert bruno["person_attendee_id"] == holders["Bruno Durand"]
    assert {h["full_name"] for h in listing["uninvited_holders"]} == {"David Leroy", "Emma Moreau"}

    again = await client.post(
        f"/api/v1/occurrences/{occurrence_id}/invitees/from-holders",
        headers=admin,
        json={"attendee_ids": [holders["Bruno Durand"]]},
    )
    assert again.json() == {"added": 0, "skipped": 1}
    missing = await client.post(
        "/api/v1/occurrences/999/invitees/from-holders", headers=admin, json={"attendee_ids": ["x"]}
    )
    assert missing.status_code == 404


async def test_delete_invitees(client, admin, setup_data):
    occurrence_id = setup_data["occurrence_id"]
    await _import(client, admin, occurrence_id, "alice@example.org\nzoe@example.org\nbob@example.org")
    zoe = _by_email(await _invitees(client, admin, occurrence_id))["zoe@example.org"]

    assert (await client.delete(f"/api/v1/invitees/{zoe['id']}", headers=admin)).status_code == 204
    assert (await client.delete(f"/api/v1/invitees/{zoe['id']}", headers=admin)).status_code == 404
    emptied = await client.delete(f"/api/v1/occurrences/{occurrence_id}/invitees", headers=admin)
    assert emptied.json() == {"deleted": 2}
    assert (await _invitees(client, admin, occurrence_id))["invitees"] == []


async def test_change_the_group_of_several_invitees(client, admin, setup_data):
    occurrence_id = setup_data["occurrence_id"]
    await _import(client, admin, occurrence_id, "alice@example.org\nzoe@example.org", group="Vague 1")
    await _import(client, admin, occurrence_id, "bob@example.org")
    invitees = _by_email(await _invitees(client, admin, occurrence_id))
    alice, zoe, bob = (invitees[f"{name}@example.org"]["id"] for name in ("alice", "zoe", "bob"))

    def set_group(ids: list[int], group: str):
        return client.post(
            f"/api/v1/occurrences/{occurrence_id}/invitees/group",
            headers=admin,
            json={"invitee_ids": ids, "group": group},
        )

    # Alice, with a ticket, moves as Bob does; Zoé is not asked for.
    assert (await set_group([alice, bob], " Vague 2 ")).json() == {"changed": 2}
    assert (await set_group([alice, zoe], "Vague 2")).json() == {"changed": 1}
    assert (await _invitees(client, admin, occurrence_id))["groups"] == ["Vague 2"]
    assert (await set_group([bob], "")).json() == {"changed": 1}
    assert (await set_group([bob, 999_999], "Vague 3")).status_code == 400
    assert (await set_group([bob], "x" * 65)).status_code == 422
    invitees = _by_email(await _invitees(client, admin, occurrence_id))
    assert [invitees[f"{n}@example.org"]["group"] for n in ("alice", "zoe", "bob")] == [
        "Vague 2",
        "Vague 2",
        "",
    ]


async def test_delete_several_invitees(client, admin, setup_data):
    occurrence_id = setup_data["occurrence_id"]
    await _import(client, admin, occurrence_id, "alice@example.org\nzoe@example.org\nbob@example.org")
    invitees = _by_email(await _invitees(client, admin, occurrence_id))
    ids = [invitees["alice@example.org"]["id"], invitees["zoe@example.org"]["id"]]
    url = f"/api/v1/occurrences/{occurrence_id}/invitees/remove"

    refused = await client.post(url, headers=admin, json={"invitee_ids": [*ids, 999_999]})
    assert refused.status_code == 400
    assert len((await _invitees(client, admin, occurrence_id))["invitees"]) == 3  # nothing deleted
    removed = await client.post(url, headers=admin, json={"invitee_ids": [*ids, ids[0]]})
    assert removed.json() == {"deleted": 2}
    assert list(_by_email(await _invitees(client, admin, occurrence_id))) == ["bob@example.org"]


async def test_unknown_occurrence(client, admin):
    assert (await client.get("/api/v1/occurrences/999/invitees", headers=admin)).status_code == 404
    assert (await _import(client, admin, 999, "a@example.org")).status_code == 404
    assert (await client.delete("/api/v1/occurrences/999/invitees", headers=admin)).status_code == 404


async def test_only_admins_manage_invitees(client, admin, member, setup_data):
    occurrence_id = setup_data["occurrence_id"]
    assert (
        await client.get(f"/api/v1/occurrences/{occurrence_id}/invitees", headers=member)
    ).status_code == 403
    assert (await _import(client, member, occurrence_id, "a@example.org")).status_code == 403
    for path, extra in (("group", {"group": "Staff"}), ("remove", {})):
        response = await client.post(
            f"/api/v1/occurrences/{occurrence_id}/invitees/{path}",
            headers=member,
            json={"invitee_ids": [1], **extra},
        )
        assert response.status_code == 403


async def test_answering_which_ticket_is_whose(client, admin, member, setup_data):
    occurrence_id = setup_data["occurrence_id"]
    await _import(client, admin, occurrence_id, "autre@example.org;David;Leroy\nchloe@example.org;Zoé;Autre")
    checks = {c["email"]: c for c in (await _invitees(client, admin, occurrence_id))["to_check"]}
    assert checks["autre@example.org"]["reason"] == "same_name"
    assert [t["full_name"] for t in checks["autre@example.org"]["tickets"]] == ["David Leroy"]
    buyer = checks["chloe@example.org"]
    assert buyer["reason"] == "bought_several" and len(buyer["tickets"]) == 2

    url = f"/api/v1/invitees/{buyer['invitee_id']}/not-holders"
    body = {"attendee_ids": [ticket["attendee_id"] for ticket in buyer["tickets"]]}
    assert (await client.post(url, headers=member, json=body)).status_code == 403
    assert (await client.post(url, headers=admin, json={"attendee_ids": []})).status_code == 422
    assert (
        await client.post("/api/v1/invitees/9999/not-holders", headers=admin, json=body)
    ).status_code == 404
    assert (await client.post(url, headers=admin, json=body)).status_code == 200
    left = (await _invitees(client, admin, occurrence_id))["to_check"]
    assert [check["email"] for check in left] == ["autre@example.org"]


async def test_tickets_bought_together_share_their_order(client, admin, setup_data):
    occurrence_id = setup_data["occurrence_id"]
    attendees = (await client.get(f"/api/v1/occurrences/{occurrence_id}/attendees", headers=admin)).json()
    contacts = (await client.get(f"/api/v1/occurrences/{occurrence_id}/mail-contacts", headers=admin)).json()[
        "contacts"
    ]
    orders = {a["name"]: a["order_id"] for a in attendees}
    assert orders["Chloé"] == orders["David"] != orders["Alice"]
    assert {c["full_name"]: c["ticket_email"] for c in contacts}["David Leroy"] == "chloe@example.org"
    assert {c["attendee_id"]: c["order_id"] for c in contacts} == {a["id"]: a["order_id"] for a in attendees}
