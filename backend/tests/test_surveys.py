from app.mailing.domain.services.html_formatting import apply_pseudo_markdown, format_html_text_nodes
from app.surveys.domain.services.definition_codec import definition_from_dict
from app.surveys.domain.services.visibility import keep_visible_answers

DEFINITION = {
    "description": "Inscription",
    "pages": [
        {
            "key": "p1",
            "title": "Toi",
            "questions": [
                {"key": "vegetarian", "label": "Végétarien ?", "type": "boolean"},
                {
                    "key": "allergies",
                    "label": "Allergies",
                    "type": "text",
                    "visible_if": {"question_key": "vegetarian", "operator": "is_true"},
                },
            ],
        },
        {
            "key": "p2",
            "questions": [
                {
                    "key": "shift",
                    "label": "Créneau",
                    "type": "radio",
                    "required": True,
                    "options": [{"label": "Matin", "value": "am"}, {"label": "Soir", "value": "pm"}],
                },
            ],
        },
    ],
}


def test_hidden_answers_are_dropped():
    definition = definition_from_dict(DEFINITION)
    answers = {"vegetarian": False, "allergies": "noix", "shift": "am"}
    assert keep_visible_answers(definition, answers) == {"vegetarian": False, "shift": "am"}


def test_pseudo_markdown_and_escaping():
    assert apply_pseudo_markdown("**a** __b__ **c") == "<b>a</b> <i>b</i> <b>c</b>"
    assert (
        format_html_text_nodes('<p class="x">été **ok**</p>')
        == '<p class="x">&eacute;t&eacute; <b>ok</b></p>'
    )


async def create_survey(client, headers, occurrence_id, slug="inscription"):
    return await client.post(
        "/api/v1/surveys",
        headers=headers,
        json={"slug": slug, "title": "Inscription", "occurrence_id": occurrence_id, "definition": DEFINITION},
    )


async def test_invalid_definition_is_rejected(client, member, setup_data):
    bad = {"pages": [{"key": "p", "questions": [{"key": "q", "label": "Q", "type": "radio"}]}]}
    response = await client.post(
        "/api/v1/surveys",
        headers=member,
        json={"slug": "bad", "title": "Bad", "occurrence_id": setup_data["occurrence_id"], "definition": bad},
    )
    assert response.status_code == 400 and "requires options" in response.json()["detail"]


async def test_public_answer_flow(client, member, treasurer, setup_data):
    assert (await create_survey(client, member, setup_data["occurrence_id"])).status_code == 201
    assert (await create_survey(client, member, setup_data["occurrence_id"])).status_code == 409

    public = await client.get("/api/v1/public/surveys/inscription")
    assert (
        public.status_code == 200
        and public.json()["definition"]["pages"][1]["questions"][0]["key"] == "shift"
    )

    assert (
        await client.post("/api/v1/public/surveys/inscription/lookup", json={"order_id": 42})
    ).status_code == 404
    lookup = await client.post("/api/v1/public/surveys/inscription/lookup", json={"order_id": 1003})
    attendees = lookup.json()["attendees"]
    assert sorted(a["display_name"] for a in attendees) == ["Chloé Petit", "David Leroy"]
    attendee_id = attendees[0]["attendee_id"]

    load = {"order_id": 1003, "attendee_id": attendee_id}
    first = await client.post("/api/v1/public/surveys/inscription/my-answers", json=load)
    assert first.json() == {"answers": None, "previous_answers_loaded": False}
    wrong = await client.post(
        "/api/v1/public/surveys/inscription/my-answers", json={**load, "order_id": 1001}
    )
    assert wrong.status_code == 404

    saved = await client.put(
        "/api/v1/public/surveys/inscription/my-answers",
        json={**load, "answers": {"vegetarian": True, "allergies": "noix", "shift": "pm"}},
    )
    assert saved.status_code == 200
    again = (await client.post("/api/v1/public/surveys/inscription/my-answers", json=load)).json()
    assert again["previous_answers_loaded"] and again["answers"]["allergies"] == "noix"

    table = (await client.get("/api/v1/surveys/inscription/answers", headers=treasurer)).json()
    assert table["columns"][-3:] == ["vegetarian", "allergies", "shift"]
    assert table["rows"][0]["vegetarian"] == "1"
    missing = (await client.get("/api/v1/surveys/inscription/missing-answers", headers=treasurer)).json()
    assert len(missing["rows"]) == 4
    csv = await client.get("/api/v1/surveys/inscription/answers/csv", headers=treasurer)
    assert csv.content.startswith("﻿".encode()) and ";" in csv.text

    lock = await client.put(
        "/api/v1/surveys/inscription/answers-lock", headers=treasurer, json={"answers_locked": True}
    )
    assert lock.json()["answers_locked"] is True and lock.json()["answers_count"] == 1
    locked = await client.put("/api/v1/public/surveys/inscription/my-answers", json={**load, "answers": {}})
    assert locked.status_code == 423

    await client.post("/api/v1/surveys/inscription/mark-deleted", headers=member)
    assert (await client.get("/api/v1/public/surveys/inscription")).status_code == 404
    listed = await client.get(
        f"/api/v1/occurrences/{setup_data['occurrence_id']}/surveys?include_deleted=true", headers=member
    )
    assert [s["is_deleted"] for s in listed.json()] == [True]


async def test_order_lookup_is_rate_limited(client, member, setup_data):
    await create_survey(client, member, setup_data["occurrence_id"])
    statuses = [
        (await client.post("/api/v1/public/surveys/inscription/lookup", json={"order_id": n})).status_code
        for n in range(12)
    ]
    assert statuses[:8] == [404] * 8 and statuses[-1] == 429


async def test_rate_limit_ignores_made_up_forwarded_addresses(client, member, setup_data):
    await create_survey(client, member, setup_data["occurrence_id"])
    statuses = [
        (
            await client.post(
                "/api/v1/public/surveys/inscription/lookup",
                json={"order_id": n},
                headers={"X-Forwarded-For": f"10.0.0.{n}, 203.0.113.7"},  # the proxy adds the last one
            )
        ).status_code
        for n in range(12)
    ]
    assert statuses[-1] == 429


async def test_survey_needs_an_existing_occurrence(client, member, setup_data):
    assert (await create_survey(client, member, 999)).status_code == 400
    await create_survey(client, member, setup_data["occurrence_id"])
    moved = await client.put(
        "/api/v1/surveys/inscription",
        headers=member,
        json={"title": "Inscription", "occurrence_id": 999, "definition": DEFINITION},
    )
    assert moved.status_code == 400
