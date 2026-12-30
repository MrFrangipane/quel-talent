import pytest

from app.content.domain.models.content import new_field_key
from tests.conftest import email, mjml, section

SHEET = {
    "name": " Aperion IV ",
    "color": "d259df",
    "secondary_color": "877d8c",
    "background_color": "#000000",
    "text_color": "#ffffff",
    "banner_url": "https://x.example.org/b.png",
    "logo_url": "https://x.example.org/l.png",
    "description": " **Aperion IV** est la 3ème planète. ",
}
SAVED = SHEET | {
    "name": "Aperion IV",
    "color": "#d259df",
    "secondary_color": "#877d8c",
    "description": "**Aperion IV** est la 3ème planète.",
}
EMPTY = {k: "" for k in SAVED} | {"name": "x", "field_values": {}}


def _base(setup_data) -> str:
    return f"/api/v1/editions/{setup_data['edition_id']}"


async def _save_fields(client, admin, setup_data, *fields: dict) -> list[dict]:
    response = await client.put(
        f"{_base(setup_data)}/content-fields", headers=admin, json={"fields": list(fields)}
    )
    assert response.status_code == 200, response.text
    return response.json()


BIOME = {"scope": "team", "label": "Biome", "type": "text"}


@pytest.mark.parametrize(
    ("label", "taken", "key"),
    [
        ("Références & inspirations", (), "references_inspirations"),
        ("Biome", ("biome", "biome_2"), "biome_3"),
        ("Items", (), "items_2"),  # `team.items` is a method of Python's dict
        ("Name", (), "name_2"),
        ("3 mots", (), "champ_3_mots"),
        ("★", (), "champ"),
    ],
)
def test_the_variable_of_a_field_comes_from_its_label(label, taken, key):
    assert new_field_key(label, taken) == key


async def test_edition_and_teams_have_the_same_sheet(client, admin, treasurer, setup_data):
    base = _base(setup_data)
    await _save_fields(
        client, admin, setup_data, BIOME, {"scope": "edition", "label": "Lieu", "type": "text"}
    )
    blank = (await client.get(f"{base}/content", headers=treasurer)).json()
    assert (
        (blank["name"], blank["default_name"]) == ("", "Festival 2026")
        and not blank["color"]
        and blank["field_values"] == {}
    )

    edition = {**SHEET, "field_values": {"lieu": " Lille ", "biome": "pas ici"}}
    saved = (await client.put(f"{base}/content", headers=treasurer, json=edition)).json()
    assert saved == SAVED | {"field_values": {"lieu": "Lille"}, "edition_id": setup_data["edition_id"]} | {
        "default_name": "Festival 2026"
    }
    assert (await client.get(f"{base}/content", headers=treasurer)).json() == saved
    del saved["default_name"]

    team = {**SHEET, "field_values": {"biome": "métropole"}}
    created = (await client.post(f"{base}/teams", headers=treasurer, json=team)).json()
    assert created == saved | {"id": created["id"], "headcount": 0, "field_values": {"biome": "métropole"}}
    plain = {"name": "x", "color": "#ff0000"}
    emptied = (await client.put(f"/api/v1/teams/{created['id']}", headers=treasurer, json=plain)).json()
    assert {k: emptied[k] for k in EMPTY} == EMPTY | {"color": "#ff0000"}


@pytest.mark.parametrize(
    "change",
    [
        {"logo_url": "javascript:alert(1)"},
        {"banner_url": "/logo.png"},
        {"text_color": "red"},
        {"name": "x" * 256},
    ],
)
async def test_an_invalid_sheet_is_refused(client, organizer, setup_data, change):
    base = _base(setup_data)
    assert (await client.put(f"{base}/content", headers=organizer, json=SHEET | change)).status_code == 422
    assert (await client.post(f"{base}/teams", headers=organizer, json=SHEET | change)).status_code == 422


async def test_only_an_edition_can_leave_its_name_empty(client, admin, organizer, setup_data):
    base = _base(setup_data)
    saved = (await client.put(f"{base}/content", headers=organizer, json=SHEET | {"name": " "})).json()
    assert (saved["name"], saved["default_name"]) == ("", "Festival 2026")
    assert (
        await client.post(f"{base}/teams", headers=organizer, json=SHEET | {"name": ""})
    ).status_code == 422
    event = {"name": "Gala", "emoji": "x"}
    renamed = await client.put(f"/api/v1/events/{setup_data['event_id']}", headers=admin, json=event)
    assert renamed.status_code == 200, renamed.text
    assert (await client.get(f"{base}/content", headers=organizer)).json()["default_name"] == "Gala 2026"


async def test_a_field_keeps_its_variable_and_its_values(client, admin, organizer, setup_data):
    base = _base(setup_data)
    carte = {"scope": "team", "label": "Carte", "type": "image"}
    biome, carte = await _save_fields(client, admin, setup_data, BIOME, carte)
    assert (biome["key"], biome["variable"]) == ("biome", "team.biome")
    team = {"name": "Rouge", "color": "#ff0000", "field_values": {"biome": "désert", "carte": "non"}}
    refused = await client.post(f"{base}/teams", headers=organizer, json=team)
    assert refused.status_code == 400 and refused.json()["detail"].startswith("Carte : ")
    team["field_values"]["carte"] = "https://x.example.org/c.png"
    team_id = (await client.post(f"{base}/teams", headers=organizer, json=team)).json()["id"]

    # Renamed, reordered, another text type; a removed field's values come back with it.
    renamed = {**biome, "label": "Paysage", "type": "long_text"}
    after = await _save_fields(client, admin, setup_data, carte, renamed)
    assert [f["key"] for f in after] == ["carte", "biome"] and after[1]["label"] == "Paysage"
    await _save_fields(client, admin, setup_data, renamed)
    values = {"biome": "forêt"}
    kept = await client.put(
        f"/api/v1/teams/{team_id}", headers=organizer, json={**team, "field_values": values}
    )
    assert kept.json()["field_values"] == values | {"carte": "https://x.example.org/c.png"}


async def test_field_refusals(client, admin, organizer, setup_data):
    url = f"{_base(setup_data)}/content-fields"
    (biome,) = await _save_fields(client, admin, setup_data, BIOME)
    for fields in (
        [BIOME, {**BIOME, "label": "BIOME"}],
        [{**BIOME, "key": "inconnu"}],
        [{**biome, "type": "image"}],
    ):
        assert (await client.put(url, headers=admin, json={"fields": fields})).status_code == 400
    blank = {"fields": [{**BIOME, "label": " "}]}
    assert (await client.put(url, headers=admin, json=blank)).status_code == 422
    assert (await client.put(url, headers=organizer, json={"fields": []})).status_code == 403
    assert len((await client.get(url, headers=organizer)).json()) == 1
    assert (
        await client.put(
            url.replace(str(setup_data["edition_id"]), "999"), headers=admin, json={"fields": []}
        )
    ).status_code == 404


async def test_content_needs_an_account_with_a_role(client, setup_data):
    base = _base(setup_data)
    for path in ("content", "content-fields"):
        assert (await client.get(f"{base}/{path}")).status_code == 401


# ── In the emails ─────────────────────────────────────────


async def _create_template(client, admin, name: str, body: str, **more) -> dict:
    template = {"name": name, "subject": "x", "body_mjml": body, **more}
    response = await client.post("/api/v1/mail-templates", headers=admin, json=template)
    assert response.status_code == 201, response.text
    return response.json()


async def test_a_sheet_is_previewed_while_it_is_filled_in(client, admin, organizer, setup_data):
    url, base = "/api/v1/mail-templates/preview-content", _base(setup_data)
    await _save_fields(client, admin, setup_data, BIOME)
    red = (
        await client.post(f"{base}/teams", headers=organizer, json={"name": "Rouge", "color": "#ff0000"})
    ).json()
    draft = {
        "edition_id": setup_data["edition_id"],
        "scope": "team",
        "team_id": red["id"],
        "content": {"name": "Écarlate", "color": "#ff0000", "field_values": {"biome": "désert"}},
    }

    async def preview(**change) -> dict:
        response = await client.post(url, headers=organizer, json=draft | change)
        assert response.status_code == 200, response.text
        return response.json()

    simple = await preview()
    assert not simple["errors"] and "Biome : désert" in simple["text"] and simple["recipient"] is None
    edition = await preview(scope="edition", team_id=None, content={"name": "TMRLD"})
    assert not edition["errors"] and edition["text"].startswith("TMRLD")
    unnamed = await preview(scope="edition", team_id=None, content={})
    assert unnamed["text"].startswith("Festival 2026") and unnamed["subject"] == "Festival 2026"

    body = email(
        section("{{ team.name }} / {{ team.logo }}"), section("{% for t in teams %}{{ t.name }}{% endfor %}")
    )
    first = await _create_template(client, admin, "A", body, preview_scope="team")
    chosen = await preview()
    assert chosen["text"].startswith("Écarlate /\n\nÉcarlate")
    assert chosen["missing"] == [{"source": "Écarlate", "label": "logo", "recipient_count": 1}]
    # One template per kind of sheet: the last one chosen.
    await _create_template(client, admin, "B", mjml("autre"), preview_scope="team")
    assert (await preview())["text"].startswith("autre")
    listed = (await client.get("/api/v1/mail-templates", headers=admin)).json()
    assert [t["preview_scope"] for t in listed] == [None, "team"] and listed[0]["id"] == first["id"]

    assert (await client.post(url, json=draft)).status_code == 401
    assert (await client.post(url, headers=organizer, json=draft | {"edition_id": 999})).status_code == 404


async def test_the_summary_says_what_is_empty_and_for_how_many(client, admin, setup_data):
    base, edition_id = _base(setup_data), setup_data["edition_id"]
    red = (
        await client.post(f"{base}/teams", headers=admin, json={"name": "Rouge", "color": "#ff0000"})
    ).json()
    attendees = (await client.get(f"{base}/attendees", headers=admin)).json()
    for attendee in attendees[:2]:
        await client.put(
            f"{base}/attendees/{attendee['id']}",
            headers=admin,
            json={"is_staff": False, "team_id": red["id"]},
        )
    body = mjml("{{ team.name }} {{ team.description }} {{ team.banner or edition.banner or '' }}")
    template = await _create_template(client, admin, "A", body)
    request = {"template_id": template["id"], "recipient_filter": {"edition_id": edition_id}}
    summary = (
        await client.post("/api/v1/mail-campaigns/recipients-summary", headers=admin, json=request)
    ).json()
    assert summary["rendering_failures"] == []
    assert summary["missing"] == [
        {"source": "", "label": "", "recipient_count": len(attendees) - 2},
        {"source": "Rouge", "label": "description", "recipient_count": 2},
    ]


async def test_a_field_the_edition_does_not_have_stops_the_sending(client, admin, setup_data):
    edition_id = setup_data["edition_id"]
    (biome,) = await _save_fields(client, admin, setup_data, BIOME)
    template = await _create_template(client, admin, "A", mjml("{{ team.biome }}"))
    names = [v["name"] for v in (await client.get("/api/v1/mail-variables", headers=admin)).json()]
    assert "team.biome" in names
    await _save_fields(client, admin, setup_data)
    names = [
        v["name"]
        for v in (await client.get(f"/api/v1/mail-variables?edition_id={edition_id}", headers=admin)).json()
    ]
    assert "team.biome" not in names and "team.name" in names
    request = {"template_id": template["id"], "recipient_filter": {"edition_id": edition_id}}
    summary = (
        await client.post("/api/v1/mail-campaigns/recipients-summary", headers=admin, json=request)
    ).json()
    assert len(summary["rendering_failures"]) == summary["recipient_count"] > 0
    assert "champ inconnu « biome »" in summary["rendering_failures"][0]["error"]
