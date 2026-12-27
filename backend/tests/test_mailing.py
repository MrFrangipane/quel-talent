from datetime import date
from pathlib import Path

import httpx
import pytest

from app.config import settings
from app.events.infrastructure.persistence.sqlalchemy_event_repository import (
    SqlAlchemyEventRepository,
    SqlAlchemyOccurrenceRepository,
)
from app.mailing.dependencies import get_mail_sender
from app.mailing.domain.models.recipient import (
    ALLOWED_VARIABLE_NAMES,
    MAIL_VARIABLES,
    AudienceOccurrence,
    RecipientContext,
    RecipientTeam,
)
from app.mailing.domain.models.recipient_filter import RecipientFilter, StaffFilter
from app.mailing.domain.services.html_to_text import html_to_text
from app.mailing.domain.services.mail_renderer import MailRenderingError
from app.mailing.domain.services.mail_sender import MailSendingError, OutgoingMail
from app.mailing.infrastructure.brevo.brevo_mail_sender import BrevoMailSender
from app.mailing.infrastructure.console.console_mail_sender import ConsoleMailSender
from app.mailing.infrastructure.gateways.ticketing_mail_audience import TicketingMailAudience
from app.mailing.infrastructure.rendering.sandboxed_jinja_renderer import SandboxedJinjaRenderer
from app.shared.infrastructure.helloasso.demo_helloasso_catalog import DemoHelloAssoCatalog
from app.ticketing.infrastructure.persistence.sqlalchemy_attendee_repository import (
    SqlAlchemyAttendeeAssignmentRepository,
    SqlAlchemyTeamRepository,
)
from tests.conftest import ADMIN

ALLOWED = {"first_name", "team", "options"}
MAIL = OutgoingMail("asso@example.org", "Asso", "ada@example.org", "Bonjour", "<p>Hi</p>", "Hi")


@pytest.fixture
def renderer(tmp_path):
    (tmp_path / "layout.html").write_text("<html><title>{{ subject }}</title><body>{{ body }}</body></html>")
    return SandboxedJinjaRenderer(tmp_path, {"app_name": "Asso"}, subject_prefix="[DEV] ")


# ── Checking a template ───────────────────────────────────


def test_valid_template_has_no_problem(renderer):
    body = "{% if team %}<p>{{ team.name }}</p>{% endif %}{% for o in options %}{{ o }}{% endfor %}"
    assert renderer.check("Salut {{ first_name }}", body, ALLOWED) == []


def test_unknown_variables_are_reported_for_each_part(renderer):
    assert renderer.check("{{ nickname }}", "<p>{{ password }} {{ first_name }}</p>", ALLOWED) == [
        "Objet : variable inconnue « nickname »",
        "Contenu : variable inconnue « password »",
    ]


def test_syntax_error_gives_the_line(renderer):
    problems = renderer.check("Salut", "<p>a</p>\n{% if team %}\n<p>b</p>", ALLOWED)
    assert len(problems) == 1 and problems[0].startswith("Contenu, ligne ")


def test_variables_set_in_the_template_are_not_unknown(renderer):
    assert renderer.check("x", "{% set color = 'red' %}{{ color }}", ALLOWED) == []


# ── Rendering ─────────────────────────────────────────────


def test_render_wraps_the_body_in_the_layout_and_prefixes_the_subject(renderer):
    mail = renderer.render(
        "Salut\n{{ first_name }}",
        "<p>Équipe <b>{{ team.name }}</b></p>",
        {
            "first_name": "Ada",
            "team": {"name": "Rouge"},
        },
    )
    assert mail.subject == "[DEV] Salut Ada"
    assert mail.html == "<html><title>Salut\nAda</title><body><p>Équipe <b>Rouge</b></p></body></html>"
    assert mail.text == "Équipe Rouge"


def test_values_are_escaped_in_the_body_but_not_in_the_subject(renderer):
    mail = renderer.render("{{ first_name }}", "<p>{{ first_name }}</p>", {"first_name": "<Ada & co>"})
    assert mail.subject == "[DEV] <Ada & co>"
    assert "<p>&lt;Ada &amp; co&gt;</p>" in mail.html


def test_missing_value_is_an_error_not_a_blank(renderer):
    with pytest.raises(MailRenderingError, match="name"):
        renderer.render("x", "<p>{{ team.name }}</p>", {"team": {}})


def test_sandbox_blocks_python_internals(renderer):
    with pytest.raises(MailRenderingError):
        renderer.render("x", "{{ ''.__class__.__mro__[1].__subclasses__() }}", {})


def test_the_app_layout_renders():
    real = SandboxedJinjaRenderer(
        Path(settings.resources_path) / "mailing-templates",
        {"app_name": "Asso", "logo_url": "https://x/logo.png", "home_url": "https://x"},
    )
    mail = real.render("Objet", "<p>Bonjour</p>", {})
    assert "<p>Bonjour</p>" in mail.html and "https://x/logo.png" in mail.html
    assert mail.text == "Asso\n\nBonjour\n\nAsso (https://x)"


# ── Plain-text version ────────────────────────────────────


def test_html_to_text_keeps_structure_and_links():
    html = """<html><head><title>T</title><style>p{color:red}</style></head><body>
        <h1>Bonjour</h1><p>Ligne 1<br>Ligne   2</p>
        <ul><li>Un</li><li>Deux</li></ul>
        <p><a href="https://example.org/q">le questionnaire</a> ou
        <a href="https://example.org">https://example.org</a> ou
        <a href="mailto:a@b.org">a@b.org</a></p>
        <p>&eacute;t&eacute; &amp; <script>alert(1)</script>fin</p></body></html>"""
    assert html_to_text(html) == (
        "Bonjour\n\nLigne 1\nLigne 2\n\n- Un\n- Deux\n\n"
        "le questionnaire (https://example.org/q) ou https://example.org ou a@b.org\n\n"
        "été & fin"
    )


# ── Senders ───────────────────────────────────────────────


def test_without_brevo_key_emails_are_only_logged():
    assert isinstance(get_mail_sender(), ConsoleMailSender)  # conftest empties BREVO_API_KEY


async def test_console_sender_keeps_the_emails():
    sender = ConsoleMailSender()
    await sender.send(MAIL)
    assert sender.sent == [MAIL]


def _brevo(monkeypatch, handler) -> BrevoMailSender:
    original = httpx.AsyncClient

    def client(*args, **kwargs):
        return original(*args, transport=httpx.MockTransport(handler), **kwargs)

    monkeypatch.setattr(httpx, "AsyncClient", client)
    return BrevoMailSender("https://brevo.test/v3/", "key")


async def test_brevo_sender_posts_the_email(monkeypatch):
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"], seen["key"], seen["body"] = str(request.url), request.headers["api-key"], request.content
        return httpx.Response(201, json={"messageId": "1"})

    await _brevo(monkeypatch, handler).send(MAIL)
    assert seen["url"] == "https://brevo.test/v3/smtp/email" and seen["key"] == "key"
    assert b'"to":[{"email":"ada@example.org"}]' in seen["body"].replace(b" ", b"")


async def test_brevo_refusal_becomes_a_sending_error(monkeypatch):
    sender = _brevo(monkeypatch, lambda request: httpx.Response(400, json={"message": "sender not valid"}))
    with pytest.raises(MailSendingError, match="400.*sender not valid"):
        await sender.send(MAIL)


async def test_brevo_unreachable_becomes_a_sending_error(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("no route")

    with pytest.raises(MailSendingError, match="unreachable"):
        await _brevo(monkeypatch, handler).send(MAIL)


# ── Variables ─────────────────────────────────────────────

OCCURRENCE = AudienceOccurrence(id=1, name="2026", date=date(2026, 3, 14), event_name="Festival")
RED = RecipientTeam(1, "Rouge", "#ff0000")


def _recipient(attendee_id="a", team=RED, is_staff=False, options=("Repas",)) -> RecipientContext:
    return RecipientContext(
        attendee_id=attendee_id,
        email=f"{attendee_id}@example.org",
        first_name="Alice",
        last_name="Martin",
        is_staff=is_staff,
        team=team,
        options=tuple(options),
        order_id=1001,
        occurrence=OCCURRENCE,
    )


def test_every_listed_variable_is_provided_and_renders(renderer):
    body = " | ".join(f"{{{{ {v.name} }}}}" for v in MAIL_VARIABLES)
    assert renderer.check("x", body, ALLOWED_VARIABLE_NAMES) == []
    text = renderer.render("x", body, _recipient().variables()).text
    assert text == (
        "a@example.org | Alice | Martin | Alice Martin | False"
        " | {'name': 'Rouge', 'color': '#ff0000'} | Rouge | #ff0000"
        " | ['Repas'] | 1001 | 2026 | 14/03/2026 | Festival"
    )
    assert set(_recipient().variables()) == ALLOWED_VARIABLE_NAMES


def test_without_team_a_template_can_test_it_but_not_read_its_name(renderer):
    variables = _recipient(team=None).variables()
    assert (
        renderer.render("x", "{% if team %}{{ team.name }}{% else %}sans{% endif %}", variables).text
        == "sans"
    )
    with pytest.raises(MailRenderingError):
        renderer.render("x", "{{ team.name }}", variables)


# ── Recipient filter ──────────────────────────────────────

BLUE = RecipientTeam(2, "Bleue", "#0000ff")
PEOPLE = [
    _recipient("red", team=RED),
    _recipient("blue-staff", team=BLUE, is_staff=True, options=("T-shirt",)),
    _recipient("none", team=None, options=()),
]


def _ids(recipient_filter: RecipientFilter) -> list[str]:
    return [r.attendee_id for r in recipient_filter.select(PEOPLE)]


def test_empty_filter_keeps_everyone():
    assert _ids(RecipientFilter(occurrence_id=1)) == ["red", "blue-staff", "none"]


def test_filter_by_team_and_without_team():
    assert _ids(RecipientFilter(1, team_ids=frozenset({2}))) == ["blue-staff"]
    assert _ids(RecipientFilter(1, include_no_team=True)) == ["none"]
    assert _ids(RecipientFilter(1, team_ids=frozenset({1}), include_no_team=True)) == ["red", "none"]


def test_filter_by_staff():
    assert _ids(RecipientFilter(1, staff=StaffFilter.ONLY)) == ["blue-staff"]
    assert _ids(RecipientFilter(1, staff=StaffFilter.EXCLUDE)) == ["red", "none"]


def test_filter_by_options_keeps_who_paid_any_of_them():
    assert _ids(RecipientFilter(1, option_titles=frozenset({"T-shirt", "Parking"}))) == ["blue-staff"]


def test_criteria_combine():
    combined = RecipientFilter(1, team_ids=frozenset({1, 2}), staff=StaffFilter.EXCLUDE)
    assert _ids(combined) == ["red"]


# ── Audience from ticketing ───────────────────────────────


async def _load_audience(session_factory, occurrence_id: int):
    async with session_factory() as session:
        return await TicketingMailAudience(
            SqlAlchemyEventRepository(session),
            SqlAlchemyOccurrenceRepository(session),
            DemoHelloAssoCatalog(),
            SqlAlchemyAttendeeAssignmentRepository(session),
            SqlAlchemyTeamRepository(session),
        ).load(occurrence_id)


async def test_audience_is_the_attendees_with_team_staff_options_and_order(
    client, member, setup_data, session_factory
):
    occurrence_id = setup_data["occurrence_id"]
    base = f"/api/v1/occurrences/{occurrence_id}"
    red = (
        await client.post(f"{base}/teams", headers=member, json={"name": "Rouge", "color": "#ff0000"})
    ).json()
    attendees = (await client.get(f"{base}/attendees", headers=member)).json()
    bruno = next(a for a in attendees if a["name"] == "Bruno")
    await client.put(
        f"{base}/attendees/{bruno['id']}", headers=member, json={"is_staff": True, "team_id": red["id"]}
    )

    audience = await _load_audience(session_factory, occurrence_id)

    assert audience.occurrence == AudienceOccurrence(occurrence_id, "2026", date(2026, 3, 14), "Festival")
    assert [r.first_name for r in audience.recipients] == ["Alice", "Bruno", "Chloé", "David", "Emma"]
    found = audience.find(bruno["id"])
    assert found.team == RecipientTeam(red["id"], "Rouge", "#ff0000") and found.is_staff
    assert found.options == ("Repas du samedi", "T-shirt") and found.order_id == 1002
    others = [r for r in audience.recipients if r.attendee_id != bruno["id"]]
    assert all(r.team is None and not r.is_staff for r in others)
    # Chloé and David are on the same order: one email address, one recipient each
    assert [r.email for r in audience.recipients if r.order_id == 1003] == ["chloe@example.org"] * 2


async def test_audience_of_an_unknown_occurrence_is_none(client, admin, session_factory):
    assert await _load_audience(session_factory, 999) is None


# ── Templates API ─────────────────────────────────────────

TEMPLATE = {
    "name": "Équipes",
    "subject": "{{ event.name }} : ton équipe",
    "body_html": "<p>Salut {{ first_name }}, {% if team %}tu es chez les {{ team.name }}"
    "{% else %}pas d'équipe"
    "{% endif %}.</p>",
}


async def test_template_crud(client, admin):
    created = await client.post("/api/v1/mail-templates", headers=admin, json=TEMPLATE)
    assert created.status_code == 201, created.text
    template = created.json()
    assert template["updated_by_email"] == ADMIN and template["updated_at"]

    listed = (await client.get("/api/v1/mail-templates", headers=admin)).json()
    assert [(t["id"], t["name"]) for t in listed] == [(template["id"], "Équipes")]
    assert "body_html" not in listed[0]

    url = f"/api/v1/mail-templates/{template['id']}"
    updated = await client.put(
        url, headers=admin, json={**TEMPLATE, "name": "  Équipes 2026 ", "subject": "Hop"}
    )
    assert updated.status_code == 200 and updated.json()["name"] == "Équipes 2026"
    assert (await client.get(url, headers=admin)).json()["subject"] == "Hop"

    assert (await client.delete(url, headers=admin)).status_code == 204
    assert (await client.get(url, headers=admin)).status_code == 404
    assert (await client.delete(url, headers=admin)).status_code == 404
    assert (await client.put(url, headers=admin, json=TEMPLATE)).status_code == 404


async def test_template_names_are_unique(client, admin):
    first = (await client.post("/api/v1/mail-templates", headers=admin, json=TEMPLATE)).json()
    assert (await client.post("/api/v1/mail-templates", headers=admin, json=TEMPLATE)).status_code == 409
    other = (
        await client.post("/api/v1/mail-templates", headers=admin, json={**TEMPLATE, "name": "B"})
    ).json()
    renamed = await client.put(f"/api/v1/mail-templates/{other['id']}", headers=admin, json=TEMPLATE)
    assert renamed.status_code == 409
    same = await client.put(f"/api/v1/mail-templates/{first['id']}", headers=admin, json=TEMPLATE)
    assert same.status_code == 200  # keeping its own name


async def test_invalid_template_is_not_saved(client, admin):
    bad = {**TEMPLATE, "subject": "{{ nickname }}", "body_html": "{% if team %}oops"}
    response = await client.post("/api/v1/mail-templates", headers=admin, json=bad)
    assert response.status_code == 400
    assert response.json()["detail"].split("\n")[0] == "Objet : variable inconnue « nickname »"
    assert "Contenu, ligne 1" in response.json()["detail"]
    assert (await client.get("/api/v1/mail-templates", headers=admin)).json() == []


async def test_variables_are_listed(client, admin):
    variables = (await client.get("/api/v1/mail-variables", headers=admin)).json()
    assert [v["name"] for v in variables] == [v.name for v in MAIL_VARIABLES]
    assert variables[1] == {
        "name": "first_name",
        "type": "texte",
        "description": "Prénom",
        "example": "Alice",
    }


async def test_only_admins_reach_templates(client, member, treasurer):
    for headers in (member, treasurer):
        assert (await client.get("/api/v1/mail-templates", headers=headers)).status_code == 403
        assert (
            await client.post("/api/v1/mail-templates", headers=headers, json=TEMPLATE)
        ).status_code == 403
        assert (await client.get("/api/v1/mail-variables", headers=headers)).status_code == 403


# ── Preview API ───────────────────────────────────────────


def _preview(occurrence_id: int, **overrides) -> dict:
    return {
        "subject": TEMPLATE["subject"],
        "body_html": TEMPLATE["body_html"],
        "occurrence_id": occurrence_id,
    } | (overrides)


async def test_preview_renders_for_the_first_attendee_by_default(client, admin, setup_data):
    response = await client.post(
        "/api/v1/mail-templates/preview", headers=admin, json=_preview(setup_data["occurrence_id"])
    )
    assert response.status_code == 200, response.text
    preview = response.json()
    assert preview["errors"] == [] and preview["subject"] == "Festival : ton équipe"
    assert preview["recipient"]["full_name"] == "Alice Martin"
    assert "<p>Salut Alice, pas d'équipe.</p>" in preview["html"]  # template text is not escaped
    assert "Salut Alice, pas d'équipe." in preview["text"]


async def test_preview_for_a_chosen_attendee_shows_their_team(client, admin, setup_data):
    base = f"/api/v1/occurrences/{setup_data['occurrence_id']}"
    red = (
        await client.post(f"{base}/teams", headers=admin, json={"name": "Rouge", "color": "#ff0000"})
    ).json()
    emma = next(
        a for a in (await client.get(f"{base}/attendees", headers=admin)).json() if a["name"] == "Emma"
    )
    await client.put(
        f"{base}/attendees/{emma['id']}", headers=admin, json={"is_staff": False, "team_id": red["id"]}
    )

    preview = (
        await client.post(
            "/api/v1/mail-templates/preview",
            headers=admin,
            json=_preview(setup_data["occurrence_id"], attendee_id=emma["id"]),
        )
    ).json()
    assert preview["recipient"] == {
        "attendee_id": emma["id"],
        "full_name": "Emma Moreau",
        "email": "emma@example.org",
    }
    assert "tu es chez les Rouge" in preview["text"]


async def test_preview_returns_template_problems_instead_of_failing(client, admin, setup_data):
    occurrence_id = setup_data["occurrence_id"]
    unknown = (
        await client.post(
            "/api/v1/mail-templates/preview",
            headers=admin,
            json=_preview(occurrence_id, body_html="{{ nope }}"),
        )
    ).json()
    assert unknown["errors"] == ["Contenu : variable inconnue « nope »"] and unknown["html"] == ""
    no_team = (
        await client.post(
            "/api/v1/mail-templates/preview",
            headers=admin,
            json=_preview(occurrence_id, body_html="{{ team.name }}"),
        )
    ).json()
    assert len(no_team["errors"]) == 1 and no_team["recipient"]["full_name"] == "Alice Martin"


async def test_preview_without_attendees_uses_example_values(client, admin, setup_data):
    occurrence = (
        await client.post(
            f"/api/v1/events/{setup_data['event_id']}/occurrences",
            headers=admin,
            json={"name": "2027", "date": "2027-03-13"},
        )
    ).json()
    preview = (
        await client.post("/api/v1/mail-templates/preview", headers=admin, json=_preview(occurrence["id"]))
    ).json()
    assert preview["recipient"] is None and "tu es chez les Rouge" in preview["text"]


async def test_preview_of_unknown_occurrence_or_attendee(client, admin, setup_data):
    url = "/api/v1/mail-templates/preview"
    assert (await client.post(url, headers=admin, json=_preview(999))).status_code == 404
    response = await client.post(
        url, headers=admin, json=_preview(setup_data["occurrence_id"], attendee_id="x")
    )
    assert response.status_code == 400


async def test_only_admins_preview(client, member, setup_data):
    response = await client.post(
        "/api/v1/mail-templates/preview", headers=member, json=_preview(setup_data["occurrence_id"])
    )
    assert response.status_code == 403
