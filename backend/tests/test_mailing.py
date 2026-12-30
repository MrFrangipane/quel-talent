import asyncio
import json
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import httpx
import pytest
from sqlalchemy import select, update

from app.config import settings
from app.content.domain.models.content import ContentField, ContentScope, FieldType
from app.content.infrastructure.persistence.sqlalchemy_content_repository import SqlAlchemyContentRepository
from app.events.infrastructure.persistence.sqlalchemy_event_repository import (
    SqlAlchemyEditionRepository,
    SqlAlchemyEventRepository,
)
from app.mailing.application.commands.process_delivery_queue import ProcessDeliveryQueueCommand
from app.mailing.dependencies import get_mail_account
from app.mailing.domain.models.content_sheet import NO_TEAM, ContentSheet, MissingValue
from app.mailing.domain.models.mail_style import MailFont, MailStyle
from app.mailing.domain.models.recipient import (
    MAIL_VARIABLES,
    AudienceEdition,
    RecipientContext,
    RecipientTeam,
    allowed_variable_names,
    field_variables,
)
from app.mailing.domain.models.recipient_filter import AudienceKind, RecipientFilter, StaffFilter
from app.mailing.domain.services.html_to_text import html_to_text
from app.mailing.domain.services.mail_renderer import MailRenderingError
from app.mailing.domain.services.mail_sender import (
    MailAccount,
    MailAccountError,
    MailIdentity,
    MailSendingError,
    OutgoingMail,
)
from app.mailing.domain.services.unsubscribe_links import UnsubscribeLinks
from app.mailing.infrastructure.brevo.brevo_mail_sender import BrevoMailSender
from app.mailing.infrastructure.console.console_mail_sender import ConsoleMailSender
from app.mailing.infrastructure.gateways.library_mail_media import LibraryMailMedia
from app.mailing.infrastructure.gateways.organization_mail_accounts import MailAccountFactory
from app.mailing.infrastructure.gateways.ticketing_mail_audience import TicketingMailAudience
from app.mailing.infrastructure.persistence.sqlalchemy_delivery_queue import SqlAlchemyDeliveryQueue
from app.mailing.infrastructure.persistence.sqlalchemy_mailing_orm import MailCampaignORM, MailDeliveryORM
from app.mailing.infrastructure.persistence.sqlalchemy_style_repository import SqlAlchemyMailStyleRepository
from app.mailing.infrastructure.rendering.mjml_mail_renderer import MjmlMailRenderer
from app.mailing.infrastructure.rendering.mjml_source_checker import check_mjml
from app.mailing.infrastructure.worker.delivery_worker import DeliveryWorker
from app.main import app
from app.media.domain.services.media_links import MediaLinks
from app.media.infrastructure.persistence.sqlalchemy_media_repository import SqlAlchemyMediaRepository
from app.organizations.domain.models.organization import Organization
from app.organizations.domain.models.service_accounts import Secret, SecretState, ServiceAccounts
from app.shared.infrastructure.helloasso.demo_helloasso_catalog import DemoHelloAssoCatalog
from app.ticketing.infrastructure.persistence.sqlalchemy_attendee_repository import (
    SqlAlchemyAttendeeAssignmentRepository,
    SqlAlchemyTeamRepository,
)
from app.ticketing.infrastructure.persistence.sqlalchemy_invitee_repository import SqlAlchemyInviteeRepository
from tests.conftest import ADMIN, FixedMailAccounts, email, mjml, section

ALLOWED = {"first_name", "team", "options"}
IDENTITY = MailIdentity("asso@example.org", "Asso")
ASSO = Organization(name="Asso", slug="asso")
MAIL = OutgoingMail("asso@example.org", "Asso", "ada@example.org", "Bonjour", "<p>Hi</p>", "Hi")


@pytest.fixture
def renderer(tmp_path):
    (tmp_path / "footer.mjml").write_text("")
    (tmp_path / "style.mjml").write_text("")
    return MjmlMailRenderer(tmp_path, subject_prefix="[DEV] ")


# ── Checking a template ───────────────────────────────────


def test_valid_template_has_no_problem(renderer):
    body = email(
        section("{% if team %}<p>{{ team.name }}</p>{% endif %}"),
        "{% for o in options %}",
        section("{{ o }}"),
        "{% endfor %}",
    )
    assert renderer.check("Salut {{ first_name }}", body, ALLOWED) == []


def test_unknown_variables_are_reported_for_each_part(renderer):
    assert renderer.check("{{ nickname }}", mjml("{{ password }} {{ first_name }}"), ALLOWED) == [
        "Objet : variable inconnue « nickname »",
        "Contenu : variable inconnue « password »",
    ]


def test_syntax_error_gives_the_line(renderer):
    problems = renderer.check("Salut", "<p>a</p>\n{% if team %}\n<p>b</p>", ALLOWED)
    assert len(problems) == 1 and problems[0].startswith("Contenu, ligne ")


def test_variables_set_in_the_template_are_not_unknown(renderer):
    assert renderer.check("x", mjml("{% set color = 'red' %}{{ color }}"), ALLOWED) == []


# ── Rendering ─────────────────────────────────────────────


def test_render_compiles_the_email_and_prefixes_the_subject(renderer):
    mail = renderer.render(
        "Salut\n{{ first_name }}",
        mjml("<p>Équipe <b>{{ team.name }}</b></p>"),
        {
            "first_name": "Ada",
            "team": {"name": "Rouge"},
        },
    )
    assert mail.subject == "[DEV] Salut Ada"
    assert "<p>Équipe <b>Rouge</b></p>" in mail.html and "<mj-" not in mail.html
    assert mail.text == "Équipe Rouge"


def test_values_are_escaped_in_the_body_but_not_in_the_subject(renderer):
    mail = renderer.render("{{ first_name }}", mjml("{{ first_name }}"), {"first_name": "<Ada & co>"})
    assert mail.subject == "[DEV] <Ada & co>"
    assert "&lt;Ada &amp; co&gt;" in mail.html


def test_missing_value_is_an_error_not_a_blank(renderer):
    with pytest.raises(MailRenderingError, match="name"):
        renderer.render("x", mjml("{{ team.name }}"), {"team": {}})


def test_sandbox_blocks_python_internals(renderer):
    with pytest.raises(MailRenderingError):
        renderer.render("x", mjml("{{ ''.__class__.__mro__[1].__subclasses__() }}"), {})


@pytest.fixture
def real_renderer():
    return MjmlMailRenderer(Path(settings.resources_path) / "mailing-templates")


def test_the_unsubscribe_footer_ends_every_email(real_renderer):
    mail = real_renderer.render("Objet <1>", mjml("Bonjour"), {}, "https://x/unsubscribe/abc")
    assert mail.text == "Bonjour\n\nNe plus recevoir ces emails (https://x/unsubscribe/abc)"
    assert "<title>Objet &lt;1&gt;</title>" in mail.html and 'lang="fr"' in mail.html
    assert "fonts.googleapis.com" not in mail.html


@pytest.mark.parametrize(
    "source",
    [
        '<mj-head><mj-attributes><mj-text color="#123456" /></mj-attributes></mj-head>\n' + mjml("Bonjour"),
        "<mjml><mj-head><mj-title>Le mien</mj-title><mj-attributes><mj-all color='#123456' /></mj-attributes>"
        "</mj-head>" + mjml("Bonjour") + "</mjml>",
        "<mj-head><mj-attributes><mj-class name='grand' color='#123456' /></mj-attributes></mj-head>"
        + mjml("Bonjour").replace("<mj-text", "<mj-text mj-class='grand'")
        + "\n<!-- fin -->",
    ],
)
def test_a_template_may_have_its_own_head(real_renderer, source):
    assert real_renderer.check("x", source, ALLOWED) == []
    mail = real_renderer.render("Objet", source, {}, "https://x/u")
    assert "#123456" in mail.html and mail.text.endswith("Ne plus recevoir ces emails (https://x/u)")
    assert mail.html.count("<title>") == 1
    assert ("<title>Le mien</title>" in mail.html) == ("Le mien" in source)


# ── Default style ─────────────────────────────────────────

STYLE = MailStyle(MailFont.TREBUCHET, 17, "#ffff00", "#101010", "#fafafa")


def test_emails_have_the_default_style(real_renderer):
    body = email(
        section("Bonjour"),
        "<mj-section><mj-column><mj-button href='x'>B</mj-button></mj-column></mj-section>",
    )
    html = real_renderer.render("x", body, {}, style=STYLE).html
    for written in ("Trebuchet MS, Arial, sans-serif", "17px", "#ffff00", "#101010", "#fafafa"):
        assert written in html
    assert "#18181b" in html  # readable on the yellow button


@pytest.mark.parametrize("head", ["<mj-head>{}</mj-head>", "<mjml><mj-head>{}</mj-head>"])
def test_a_template_wins_over_the_default_style(real_renderer, head):
    own = '<mj-attributes><mj-all color="#123456" /><mj-text font-size="22px" /></mj-attributes>'
    body = mjml("Bonjour").replace("<mj-body", '<mj-body background-color="#abcdef"')
    source = head.format(own) + body + ("</mjml>" if "<mjml>" in head else "")
    html = real_renderer.render("x", source, {}, style=STYLE).html
    assert "#123456" in html and "22px" in html and "#abcdef" in html and "Trebuchet MS" in html
    assert "#fafafa" not in html and "#101010" not in html


def test_an_empty_head_does_not_hide_the_default_style(real_renderer):
    assert "Trebuchet MS" in real_renderer.render("x", "<mj-head />" + mjml("a"), {}, style=STYLE).html


def test_emails_call_an_edition_by_its_own_name_unless_told_otherwise():
    def name(content: ContentSheet | None) -> str:
        return replace(EDITION, content=content).edition_sheet.variables()["name"]

    assert name(None) == name(ContentSheet("", color="#00ff00")) == "Festival 2026"
    assert name(ContentSheet("TMRLD 26")) == "TMRLD 26"


def test_an_edition_changes_the_colors_it_chose():
    def style(**colors) -> MailStyle:
        return replace(EDITION, default_style=STYLE, content=ContentSheet("E", **colors)).style

    assert style() == STYLE
    assert style(color="#00ff00") == replace(STYLE, color="#00ff00")
    # The default text would be unreadable on this background, unless it was asked for.
    assert style(background_color="#ffffff").text_color == "#18181b"
    assert style(background_color="#ffffff", text_color="#fafafa").text_color == "#fafafa"
    sheet = replace(EDITION, default_style=STYLE).edition_sheet.variables()
    assert sheet["color"] == "#ffff00" and not sheet["secondary_color"]


async def test_the_style_is_saved_and_used(client, admin, organizer, setup_data):
    url = "/api/v1/mail-style"
    saved = (await client.get(url, headers=admin)).json()
    assert saved["font"] == "Helvetica" and saved["text_size"] == 15
    changed = saved | {"font": "Georgia", "text_size": 18, "color": "00ff00"}
    for _ in range(2):  # created, then replaced
        response = await client.put(url, headers=admin, json=changed)
        assert response.status_code == 200 and response.json()["color"] == "#00ff00"
    preview = {
        "subject": "x",
        "body_mjml": mjml("{{ edition.color }}"),
        "edition_id": setup_data["edition_id"],
    }
    shown = (await client.post("/api/v1/mail-templates/preview", headers=admin, json=preview)).json()
    assert "Georgia, serif" in shown["html"] and "18px" in shown["html"] and "#00ff00" in shown["text"]
    for wrong in ({"text_size": 40}, {"color": ""}, {"font": "Comic Sans"}):
        assert (await client.put(url, headers=admin, json=changed | wrong)).status_code == 422
    assert (await client.put(url, headers=organizer, json=changed)).status_code == 403


# ── Checking the MJML ─────────────────────────────────────


def test_jinja_around_sections_and_in_attributes_is_valid():
    source = """<mj-body>{% if team %}
<mj-section background-color="{{ team.color }}" padding="16px 0"><mj-column>
  <mj-text align="center" {% if options %}color="#fff"{% endif %}>{{ team.name }}<br>à bientôt</mj-text>
  <mj-button href="{{ ticket_url }}">Billet</mj-button><mj-divider />
</mj-column></mj-section>
{% endif %}<!-- fin --></mj-body>"""
    assert check_mjml(source) == []


@pytest.mark.parametrize(
    ("source", "problems"),
    [
        (
            mjml("a").replace("mj-text", "mj-txt"),
            ["balise inconnue <mj-txt>, vouliez-vous écrire <mj-text> ?"],
        ),
        (
            mjml("a").replace("<mj-text", '<mj-text colr="red"'),
            ["attribut inconnu « colr » sur <mj-text>, vouliez-vous écrire « color » ?"],
        ),
        (
            mjml("a").replace("<mj-text", '<mj-text font-size="big"'),
            ["valeur « big » non valable pour « font-size » sur <mj-text>"],
        ),
        (mjml("a").replace("<mj-text", "<mj-text color=red x"), ["attribut inconnu « x » sur <mj-text>"]),
        (
            mjml("a").replace("<mj-text", "<mj-text color=red"),
            ["MJML illisible : vérifiez les guillemets des attributs et la fermeture des balises"],
        ),
        (mjml("<p>a"), ["<p> n'est pas fermée"]),
        (mjml("a</b>"), ["</b> ne ferme aucune balise"]),
        ("Bonjour", ["texte hors d'un bloc : placez-le dans <mj-text>"]),
        ("<p>Bonjour</p>", ["<p> doit être dans un bloc <mj-text>"]),
        ("<mj-body><mj-text>a</mj-text></mj-body>", ["<mj-text> doit être dans <mj-column> ou <mj-hero>"]),
        (
            "<mj-body><mj-column></mj-column></mj-body>",
            ["<mj-column> doit être dans <mj-section> ou <mj-group>"],
        ),
        (mjml(section("a")), ["<mj-section> doit être dans <mj-body> ou <mj-wrapper>"]),
        (section("a"), ["<mj-section> doit être dans <mj-body>"]),
        ("<mj-head></mj-head>", ["l'email doit être dans <mj-body>…</mj-body>"]),
        (mjml("a") * 2, ["un email n'a qu'un seul <mj-body>"]),
        (
            mjml("a").replace("<mj-body", '<mj-body colr="red"'),
            ["attribut inconnu « colr » sur <mj-body>"],
        ),
        ('<mj-include path="/etc/passwd" />', ["balise inconnue <mj-include>"]),
        ("</mj-body>", ["</mj-body> ne ferme aucune balise"]),
    ],
)
def test_mjml_problems_are_explained(source, problems):
    found = [
        problem.split(" : ", 1)[1] if problem.startswith("ligne") else problem
        for problem in check_mjml(source)
    ]
    assert found[: len(problems)] == problems


def test_mjml_problems_give_their_line(renderer):
    body = email(section("{% if team %}\n{{ team.name }}{% endif %}"), "\n\n", section("\n<b>a"))
    assert renderer.check("x", body, ALLOWED) == ["Contenu, ligne 5 : <b> n'est pas fermée"]


def test_a_missing_quote_is_reported():
    assert len(check_mjml(mjml('<a href="https://x>lien</a>'))) >= 1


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
    account = MailAccountFactory("https://brevo.test", "server@x.org").build(ASSO, ServiceAccounts())
    assert isinstance(account.sender, ConsoleMailSender)
    assert account.identity == MailIdentity("server@x.org", "Asso")


def test_an_organization_sends_with_its_own_account():
    accounts = ServiceAccounts(
        brevo_api_key=Secret.of("key"), mail_from_email="asso@x.org", mail_from_name="Le bureau"
    )
    account = MailAccountFactory("https://brevo.test", "server@x.org").build(ASSO, accounts)
    assert isinstance(account.sender, BrevoMailSender)
    assert account.identity == MailIdentity("asso@x.org", "Le bureau")


async def test_an_unreadable_key_never_counts_emails_as_sent():
    accounts = ServiceAccounts(brevo_api_key=Secret(state=SecretState.UNREADABLE))
    account = MailAccountFactory("https://brevo.test", "server@x.org").build(ASSO, accounts)
    with pytest.raises(MailAccountError, match="saisir à nouveau"):
        await account.sender.send(MAIL)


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


async def test_brevo_sender_passes_the_unsubscribe_headers(monkeypatch):
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["body"] = json.loads(request.content)
        return httpx.Response(201, json={"messageId": "1"})

    headers = UnsubscribeLinks("https://qt.example.org").headers("tok")
    await _brevo(monkeypatch, handler).send(replace(MAIL, headers=headers))
    assert seen["body"]["headers"] == {
        "List-Unsubscribe": "<https://qt.example.org/api/v1/public/unsubscribe/tok>",
        "List-Unsubscribe-Post": "List-Unsubscribe=One-Click",
    }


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

EDITION = AudienceEdition(
    id=1, name="2026", date=date(2026, 3, 14), event_name="Festival", ticket_url="https://tickets.example.org"
)
RED = RecipientTeam("Rouge", "#ff0000", id=1)


def _recipient(attendee_id="a", team=RED, is_staff=False, options=("Repas",)) -> RecipientContext:
    return RecipientContext(
        contact_key=f"attendee:{attendee_id}",
        email=f"{attendee_id}@example.org",
        first_name="Alice",
        last_name="Martin",
        edition=EDITION,
        attendee_id=attendee_id,
        has_ticket=True,
        is_staff=is_staff,
        team=team,
        options=tuple(options),
        order_id=1001,
    )


def _invitee(invitee_id: int, group: str = "", has_ticket: bool = False) -> RecipientContext:
    return RecipientContext(
        contact_key=f"invitee:{invitee_id}",
        email=f"i{invitee_id}@example.org",
        first_name="Zoé",
        last_name="",
        edition=EDITION,
        invitee_id=invitee_id,
        is_invited=True,
        has_ticket=has_ticket,
        group=group,
    )


def test_every_listed_variable_is_provided_and_renders(renderer):
    variables = [*MAIL_VARIABLES, *field_variables(FIELDS)]
    body = mjml(" | ".join(f"{{{{ {v.name} }}}}" for v in variables))
    allowed = allowed_variable_names(FIELDS)
    assert renderer.check("x", body, allowed) == []
    recipient = replace(_recipient(team=LORE), edition=replace(EDITION, fields=FIELDS))
    text = renderer.render("x", body, recipient.variables()).text
    assert "a@example.org | Alice | Martin | Alice Martin | True | False | 1001 |" in text
    assert "| Festival 2026 |" in text and "| 14/03/2026 | https://tickets.example.org |" in text


def _names(value, prefix="") -> set[str]:
    """Dotted names of the variables; the items of a list are read under the list's name."""
    if isinstance(value, list):
        return set().union(*(_names(item, prefix) for item in value))
    if not isinstance(value, dict):
        return set()
    return set().union(*({f"{prefix}{key}"} | _names(item, f"{prefix}{key}.") for key, item in value.items()))


FIELDS = (
    ContentField(ContentScope.TEAM, "biome", "Biome", FieldType.TEXT),
    ContentField(ContentScope.TEAM, "refs", "Références", FieldType.LONG_TEXT),
    ContentField(ContentScope.TEAM, "carte", "Carte", FieldType.IMAGE),
    ContentField(ContentScope.EDITION, "lieu", "Lieu", FieldType.TEXT),
)
LORE = RecipientTeam(
    "Aperion IV",
    "#d259df",
    secondary_color="#877d8c",
    description="**Aperion IV** est la __3ème__ planète.\n\nLa Teuff <3 y est permanente",
    logo="https://x.example.org/a.png?a=1&b=2",
    banner="https://x.example.org/b.png",
    fields=FIELDS[:3],
    field_values={
        "biome": "métropole",
        "refs": "**Blade Runner** & co",
        "carte": "https://x.example.org/c.png",
    },
    id=3,
)


def test_the_checked_names_are_the_provided_ones():
    content = ContentSheet("Festival 2026", field_values={"lieu": "Lille"})
    edition = replace(EDITION, teams=(LORE,), content=content, fields=FIELDS, media={"plan": "x"})
    recipient = replace(_recipient(team=LORE), edition=edition)
    assert _names(recipient.variables()) == allowed_variable_names(FIELDS, ["plan"])


# ── Empty values ──────────────────────────────────────────


def test_what_an_email_writes_and_nobody_filled_in_is_noted(renderer):
    body = email(
        section("{{ team.name }} {{ team.description }} {{ team.biome }} {{ team.description }}"),
        "{% if team.logo %}",
        section("{{ team.logo }}"),
        "{% endif %}",
        section(
            "{{ team.banner or edition.banner or 'rien' }} {{ edition.secondary_color or edition.lieu }}"
        ),
    )
    edition = replace(EDITION, fields=FIELDS)
    team = replace(RED, fields=FIELDS[:3])
    mail = renderer.render(
        "{{ team.biome }}", body, replace(_recipient(team=team), edition=edition).variables()
    )
    assert mail.missing == (
        MissingValue("Rouge", "Biome"),
        MissingValue("Rouge", "description"),
        MissingValue("Festival 2026", "Lieu"),
    )
    nobody = replace(_recipient(team=None), edition=edition)
    without_team = renderer.render("x", body.replace(" or edition.lieu", ""), nobody.variables())
    assert without_team.missing == (NO_TEAM, MissingValue("Festival 2026", "couleur secondaire"))
    assert renderer.render("x", mjml("a"), nobody.variables()).missing == ()


def test_a_readable_color_can_be_asked_for(renderer):
    body = mjml("{{ team.color|readable }} {{ '#ffff00'|readable }} {{ team.text_color|readable }}")
    mail = renderer.render("x", body, _recipient().variables())
    assert mail.text == "#ffffff #18181b"


# ── Team lore ─────────────────────────────────────────────


def test_a_team_description_is_formatted_and_escaped(renderer):
    variables = _recipient(team=LORE).variables()
    mail = renderer.render("{{ team.description }}", mjml("{{ team.description }}"), variables)
    assert (
        "<strong>Aperion IV</strong> est la <em>3ème</em> planète.<br /><br />La Teuff &lt;3 y est"
        in mail.html
    )
    assert mail.subject == "[DEV] Aperion IV est la 3ème planète. La Teuff <3 y est permanente"
    assert mail.text == "Aperion IV est la 3ème planète.\n\nLa Teuff <3 y est permanente"


@pytest.mark.parametrize(
    ("written", "html"),
    [
        ("**a __b__ c**", "<strong>a <em>b</em> c</strong>"),
        ("**a __b** c__", "<strong>a __b</strong> c__"),
        ("2 ** 3 et __init", "2 ** 3 et __init"),
        ("**a\nb**", "**a<br />b**"),
        ("**<b>**", "<strong>&lt;b&gt;</strong>"),
    ],
)
def test_unpaired_marks_stay_as_typed(renderer, written, html):
    variables = _recipient(team=replace(LORE, description=written)).variables()
    assert f">{html}</div>" in renderer.render("x", mjml("{{ team.description }}"), variables).html


def test_a_template_can_present_every_team(renderer):
    body = email("""{% for t in teams %}<mj-section background-color="{{ t.color }}"><mj-column>
      {% if t.logo %}<mj-image src="{{ t.logo }}" alt="{{ t.name }}" />{% endif %}
      <mj-text>{{ t.name }}{% for d in t.details %}<br />{{ d.label }} : {{ d.value }}{% endfor %}</mj-text>
    </mj-column></mj-section>{% endfor %}""")
    assert renderer.check("x", body, allowed_variable_names(FIELDS)) == []
    recipient = replace(_recipient(), edition=replace(EDITION, teams=(LORE, RED)))
    mail = renderer.render("x", body, recipient.variables())
    assert mail.html.count("<img") == 1 and "https://x.example.org/a.png?a=1&amp;b=2" in mail.html
    assert "Biome : métropole\nRéférences : Blade Runner & co" in mail.text and "Rouge" in mail.text
    assert "<strong>Blade Runner</strong>" in mail.html and "c.png" not in mail.html  # an image is not a text


@pytest.mark.parametrize(
    ("source", "problems"),
    [
        (
            "{{ team.nmae }}{{ team.biome }}",
            ["ligne 1 : champ inconnu « nmae », vouliez-vous écrire « name » ?"],
        ),
        ("a\n{{ team['xyz'] }}", ["ligne 2 : champ inconnu « xyz »"]),
        ("{% for t in teams %}{{ t.colr }}{% endfor %}", ["ligne 1 : champ inconnu « colr »"]),
        (
            "{% for t in teams|sort(attribute='name') %}{{ t.xyz }}{% endfor %}",
            ["ligne 1 : champ inconnu « xyz »"],
        ),
        (
            "{% for t in teams %}{% for d in t.details %}{{ d.vlue }}{% endfor %}{% endfor %}",
            ["ligne 1 : champ inconnu « vlue »"],
        ),
        ("{{ teams[0].name }}{{ team['name'] }}{{ team.name.upper() }}{{ options.xyz }}", []),
        ("{% for t in teams %}{{ loop.index }}{% endfor %}", []),
        ("{% for team in team.details %}{{ team.label }}{% endfor %}", []),
        ("{% for x in teams %}{{ x.name }}{% endfor %}{% for x in options %}{{ x.y }}{% endfor %}", []),
        ("{% set t = team %}{{ t.xyz }}", []),  # not followed: the preview reports it
    ],
)
def test_misspelled_fields_are_reported(renderer, source, problems):
    found = renderer.check("x", mjml(source), allowed_variable_names(FIELDS))
    assert len(found) == len(problems)
    assert all(f.startswith(f"Contenu, {p}") for f, p in zip(found, problems, strict=True))


def test_without_team_a_template_can_test_it_and_writes_nothing(renderer):
    variables = _recipient(team=None).variables()
    assert (
        renderer.render("x", mjml("{% if team %}{{ team.name }}{% else %}sans{% endif %}"), variables).text
        == "sans"
    )
    assert renderer.render("x", mjml("-{{ team.name }}-"), variables).text == "--"


def test_an_invitee_without_ticket_has_empty_ticket_values(renderer):
    variables = _invitee(1).variables()
    template = "{{ has_ticket }}|{{ order_id }}|{{ options }}|{% if team %}x{% endif %}|{{ ticket_url }}"
    assert renderer.render("x", mjml(template), variables).text == "False||[]||https://tickets.example.org"


# ── Recipient filter ──────────────────────────────────────

BLUE = RecipientTeam("Bleue", "#0000ff", id=2)
PEOPLE = [
    _recipient("red", team=RED),
    _recipient("blue-staff", team=BLUE, is_staff=True, options=("T-shirt",)),
    _recipient("none", team=None, options=()),
]
INVITED = [_invitee(1, "Vague 1"), _invitee(2, "Vague 2"), _invitee(3, "Vague 1", has_ticket=True)]


def _ids(recipient_filter: RecipientFilter, people=PEOPLE) -> list[str]:
    return [r.contact_key.split(":")[1] for r in recipient_filter.select(people)]


def test_empty_filter_keeps_every_ticket_holder():
    assert _ids(RecipientFilter(edition_id=1)) == ["red", "blue-staff", "none"]
    assert _ids(RecipientFilter(edition_id=1), PEOPLE + INVITED) == ["red", "blue-staff", "none"]


def test_filter_by_audience():
    everyone = PEOPLE + INVITED
    # Invitee 3 bought tickets for a group without being told apart: not a holder, but not "without ticket".
    assert _ids(RecipientFilter(1, audience=AudienceKind.INVITED_WITHOUT_TICKET), everyone) == ["1", "2"]
    assert _ids(RecipientFilter(1, audience=AudienceKind.INVITED), everyone) == ["1", "2", "3"]
    assert len(_ids(RecipientFilter(1, audience=AudienceKind.EVERYONE), everyone)) == 6


def test_filter_by_group_keeps_only_invitees_of_those_groups():
    by_group = RecipientFilter(1, audience=AudienceKind.EVERYONE, groups=frozenset({"Vague 1"}))
    assert _ids(by_group, PEOPLE + INVITED) == ["1", "3"]


def test_ticket_criteria_keep_only_ticket_holders():
    no_staff = RecipientFilter(1, audience=AudienceKind.EVERYONE, staff=StaffFilter.EXCLUDE)
    assert _ids(no_staff, PEOPLE + INVITED) == ["red", "none"]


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


async def _load_audience(session_factory, edition_id: int):
    async with session_factory() as session:
        return await TicketingMailAudience(
            SqlAlchemyEventRepository(session),
            SqlAlchemyEditionRepository(session),
            DemoHelloAssoCatalog(),
            SqlAlchemyAttendeeAssignmentRepository(session),
            SqlAlchemyTeamRepository(session),
            SqlAlchemyInviteeRepository(session),
            SqlAlchemyContentRepository(session),
            LibraryMailMedia(SqlAlchemyMediaRepository(session), MediaLinks("https://qt.example.org")),
            SqlAlchemyMailStyleRepository(session),
        ).load(edition_id)


async def test_audience_carries_the_content_of_the_edition_and_of_every_team(
    client, admin, organizer, setup_data, session_factory
):
    base = f"/api/v1/editions/{setup_data['edition_id']}"
    fields = [
        {"scope": "team", "label": "Biome", "type": "text"},
        {"scope": "edition", "label": "Lieu", "type": "text"},
    ]
    await client.put(f"{base}/content-fields", headers=admin, json={"fields": fields})
    lore = {
        "name": "Aperion IV",
        "color": "#d259df",
        "banner_url": "https://x.example.org/b.png",
        "field_values": {"biome": "métropole"},
    }
    for body in (lore, {"name": "Rouge", "color": "#ff0000"}):
        assert (await client.post(f"{base}/teams", headers=organizer, json=body)).status_code == 201
    before = (await _load_audience(session_factory, setup_data["edition_id"])).edition
    assert before.edition_sheet.variables()["name"] == "Festival 2026"
    await client.put(
        f"{base}/content", headers=organizer, json={"name": "TMRLD", "field_values": {"lieu": "Lille"}}
    )
    edition = (await _load_audience(session_factory, setup_data["edition_id"])).edition
    sheet, team = edition.edition_sheet.variables(), edition.teams[0].variables()
    assert (sheet["name"], sheet["lieu"], sheet["banner"]) == ("TMRLD", "Lille", "")
    assert (team["biome"], team["banner"], team["logo"]) == ("métropole", "https://x.example.org/b.png", "")
    assert edition.teams[1].name == "Rouge"  # every team, even without members


async def test_audience_is_the_attendees_with_team_staff_options_and_order(
    client, organizer, setup_data, session_factory
):
    edition_id = setup_data["edition_id"]
    base = f"/api/v1/editions/{edition_id}"
    red = (
        await client.post(f"{base}/teams", headers=organizer, json={"name": "Rouge", "color": "#ff0000"})
    ).json()
    attendees = (await client.get(f"{base}/attendees", headers=organizer)).json()
    bruno = next(a for a in attendees if a["name"] == "Bruno")
    await client.put(
        f"{base}/attendees/{bruno['id']}", headers=organizer, json={"is_staff": True, "team_id": red["id"]}
    )

    audience = await _load_audience(session_factory, edition_id)

    assert audience.edition == AudienceEdition(
        edition_id,
        "2026",
        date(2026, 3, 14),
        "Festival",
        "https://www.helloasso.com/",
        teams=(RecipientTeam("Rouge", "#ff0000", id=red["id"]),),
    )
    assert [r.first_name for r in audience.recipients] == ["Alice", "Bruno", "Chloé", "David", "Emma"]
    assert all(r.has_ticket and r.is_holder and not r.is_invited for r in audience.recipients)
    found = audience.find(f"attendee:{bruno['id']}")
    assert found.team == RecipientTeam("Rouge", "#ff0000", id=red["id"]) and found.is_staff
    assert found.options == ("Repas du samedi", "T-shirt") and found.order_id == 1002
    others = [r for r in audience.recipients if r.attendee_id != bruno["id"]]
    assert all(r.team is None and not r.is_staff for r in others)
    # Chloé and David are on the same order: one email address, one recipient each
    assert [r.email for r in audience.recipients if r.order_id == 1003] == ["chloe@example.org"] * 2


async def test_audience_of_an_unknown_edition_is_none(client, admin, session_factory):
    assert await _load_audience(session_factory, 999) is None


# ── Templates API ─────────────────────────────────────────

TEMPLATE = {
    "name": "Équipes",
    "subject": "{{ edition.name }} : ton équipe",
    "body_mjml": mjml(
        "<p>Salut {{ first_name }}, {% if team %}tu es chez les {{ team.name }}"
        "{% else %}pas d'équipe{% endif %}.</p>"
    ),
}


async def test_template_crud(client, admin):
    created = await client.post("/api/v1/mail-templates", headers=admin, json=TEMPLATE)
    assert created.status_code == 201, created.text
    template = created.json()
    assert template["updated_by_email"] == ADMIN and template["updated_at"]

    listed = (await client.get("/api/v1/mail-templates", headers=admin)).json()
    assert [(t["id"], t["name"]) for t in listed] == [(template["id"], "Équipes")]
    assert "body_mjml" not in listed[0]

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
    bad = {**TEMPLATE, "subject": "{{ nickname }}", "body_mjml": "{% if team %}oops"}
    response = await client.post("/api/v1/mail-templates", headers=admin, json=bad)
    assert response.status_code == 400
    assert response.json()["detail"].split("\n")[0] == "Objet : variable inconnue « nickname »"
    assert "Contenu, ligne 1" in response.json()["detail"]
    assert (await client.get("/api/v1/mail-templates", headers=admin)).json() == []


async def test_a_template_with_a_wrong_tag_is_not_saved(client, admin):
    bad = {**TEMPLATE, "body_mjml": "<mj-body>\n<mj-txt>Salut</mj-txt></mj-body>"}
    response = await client.post("/api/v1/mail-templates", headers=admin, json=bad)
    assert response.status_code == 400
    assert response.json()["detail"].startswith("Contenu, ligne 2 : balise inconnue <mj-txt>")


async def test_variables_are_listed(client, admin):
    variables = (await client.get("/api/v1/mail-variables", headers=admin)).json()
    assert [v["name"] for v in variables] == [v.name for v in MAIL_VARIABLES]
    assert variables[1] == {
        "name": "first_name",
        "type": "texte",
        "description": "Prénom",
        "example": "Alice",
        "group": "recipient",
    }


async def test_only_admins_reach_templates(client, member, treasurer):
    for headers in (member, treasurer):
        assert (await client.get("/api/v1/mail-templates", headers=headers)).status_code == 403
        assert (
            await client.post("/api/v1/mail-templates", headers=headers, json=TEMPLATE)
        ).status_code == 403
        assert (await client.get("/api/v1/mail-variables", headers=headers)).status_code == 403


# ── Preview API ───────────────────────────────────────────


def _preview(edition_id: int, **overrides) -> dict:
    return {
        "subject": TEMPLATE["subject"],
        "body_mjml": TEMPLATE["body_mjml"],
        "edition_id": edition_id,
    } | (overrides)


async def test_preview_renders_for_the_first_attendee_by_default(client, admin, setup_data):
    response = await client.post(
        "/api/v1/mail-templates/preview", headers=admin, json=_preview(setup_data["edition_id"])
    )
    assert response.status_code == 200, response.text
    preview = response.json()
    assert preview["errors"] == [] and preview["subject"] == "Festival 2026 : ton équipe"
    assert preview["recipient"]["full_name"] == "Alice Martin"
    assert "<p>Salut Alice, pas d'équipe.</p>" in preview["html"]  # template text is not escaped
    assert "Salut Alice, pas d'équipe." in preview["text"]


async def test_preview_for_a_chosen_attendee_shows_their_team(client, admin, setup_data):
    base = f"/api/v1/editions/{setup_data['edition_id']}"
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
            json=_preview(setup_data["edition_id"], contact_key=f"attendee:{emma['id']}"),
        )
    ).json()
    assert preview["recipient"] == {
        "contact_key": f"attendee:{emma['id']}",
        "full_name": "Emma Moreau",
        "email": "emma@example.org",
    }
    assert "tu es chez les Rouge" in preview["text"]


async def test_preview_returns_template_problems_instead_of_failing(client, admin, setup_data):
    edition_id = setup_data["edition_id"]
    unknown = (
        await client.post(
            "/api/v1/mail-templates/preview",
            headers=admin,
            json=_preview(edition_id, body_mjml=mjml("{{ nope }}")),
        )
    ).json()
    assert unknown["errors"] == ["Contenu : variable inconnue « nope »"] and unknown["html"] == ""
    no_team = (
        await client.post(
            "/api/v1/mail-templates/preview",
            headers=admin,
            json=_preview(edition_id, body_mjml=mjml("{{ team.name[0] }}")),
        )
    ).json()
    assert len(no_team["errors"]) == 1 and no_team["recipient"]["full_name"] == "Alice Martin"


async def test_preview_without_attendees_uses_example_values(client, admin, setup_data):
    edition = (
        await client.post(
            f"/api/v1/events/{setup_data['event_id']}/editions",
            headers=admin,
            json={"name": "2027", "date": "2027-03-13"},
        )
    ).json()
    preview = (
        await client.post("/api/v1/mail-templates/preview", headers=admin, json=_preview(edition["id"]))
    ).json()
    assert preview["recipient"] is None and "tu es chez les Rouge" in preview["text"]


async def test_preview_of_unknown_edition_or_attendee(client, admin, setup_data):
    url = "/api/v1/mail-templates/preview"
    assert (await client.post(url, headers=admin, json=_preview(999))).status_code == 404
    response = await client.post(
        url, headers=admin, json=_preview(setup_data["edition_id"], contact_key="attendee:x")
    )
    assert response.status_code == 400


async def test_only_admins_preview(client, member, setup_data):
    response = await client.post(
        "/api/v1/mail-templates/preview", headers=member, json=_preview(setup_data["edition_id"])
    )
    assert response.status_code == 403


# ── Campaigns API ─────────────────────────────────────────


@pytest.fixture
def mail_sender():
    sender = ConsoleMailSender()
    app.dependency_overrides[get_mail_account] = lambda: MailAccount(sender, IDENTITY)
    return sender


async def _campaign_setup(client, admin, setup_data) -> dict:
    """A template, a team "Rouge" with Bruno (staff) and Emma in it."""
    edition_id = setup_data["edition_id"]
    base = f"/api/v1/editions/{edition_id}"
    red = (
        await client.post(f"{base}/teams", headers=admin, json={"name": "Rouge", "color": "#ff0000"})
    ).json()
    people = {a["name"]: a for a in (await client.get(f"{base}/attendees", headers=admin)).json()}
    for name, is_staff in (("Bruno", True), ("Emma", False)):
        await client.put(
            f"{base}/attendees/{people[name]['id']}",
            headers=admin,
            json={"is_staff": is_staff, "team_id": red["id"]},
        )
    template = (await client.post("/api/v1/mail-templates", headers=admin, json=TEMPLATE)).json()
    return {"edition_id": edition_id, "red": red["id"], "people": people, "template_id": template["id"]}


def _campaign(ctx: dict, expected: int, request_id: str = "request-0001", **filters) -> dict:
    return {
        "recipient_filter": {"edition_id": ctx["edition_id"], **filters},
        "template_id": ctx["template_id"],
        "expected_recipient_count": expected,
        "client_request_id": request_id,
    }


async def _summary(client, admin, ctx, template_id=None, **filters):
    return await client.post(
        "/api/v1/mail-campaigns/recipients-summary",
        headers=admin,
        json={
            "recipient_filter": {"edition_id": ctx["edition_id"], **filters},
            "template_id": template_id or ctx["template_id"],
        },
    )


async def test_summary_lists_recipients_and_shared_addresses(client, admin, setup_data):
    ctx = await _campaign_setup(client, admin, setup_data)
    everyone = (await _summary(client, admin, ctx)).json()
    assert everyone["recipient_count"] == 5 and everyone["rendering_failures"] == []
    assert everyone["shared_email_count"] == 1  # Chloé and David, on one order
    assert everyone["excluded_already_received"] == 0 and everyone["excluded_unsubscribed"] == 0
    bruno = next(r for r in everyone["recipients"] if r["full_name"] == "Bruno Durand")
    assert bruno == {
        "contact_key": f"attendee:{ctx['people']['Bruno']['id']}",
        "full_name": "Bruno Durand",
        "email": "bruno@example.org",
        "has_ticket": True,
        "group": "",
        "team_name": "Rouge",
        "is_staff": True,
    }
    red_not_staff = (await _summary(client, admin, ctx, team_ids=[ctx["red"]], staff="exclude")).json()
    assert [r["full_name"] for r in red_not_staff["recipients"]] == ["Emma Moreau"]
    tshirt = (await _summary(client, admin, ctx, option_titles=["T-shirt"])).json()
    assert [r["full_name"] for r in tshirt["recipients"]] == ["Bruno Durand"]


async def test_summary_lists_who_the_template_cannot_be_written_for(client, admin, setup_data):
    ctx = await _campaign_setup(client, admin, setup_data)
    strict = (
        await client.post(
            "/api/v1/mail-templates",
            headers=admin,
            json={"name": "Strict", "subject": "x", "body_mjml": mjml("{{ team.name[0] }}")},
        )
    ).json()
    summary = (await _summary(client, admin, ctx, template_id=strict["id"])).json()
    assert summary["recipient_count"] == 5
    assert sorted(f["full_name"] for f in summary["rendering_failures"]) == [
        "Alice Martin",
        "Chloé Petit",
        "David Leroy",
    ]


async def test_summary_of_unknown_template_or_edition(client, admin, setup_data):
    ctx = await _campaign_setup(client, admin, setup_data)
    assert (await _summary(client, admin, ctx, template_id=999)).status_code == 404
    assert (await _summary(client, admin, {**ctx, "edition_id": 999})).status_code == 404


async def test_admins_see_which_service_sends_the_emails(client, admin):
    response = await client.get("/api/v1/mail-sender", headers=admin)
    assert response.status_code == 200, response.text
    assert response.json() == {
        "name": "Console",
        "delivers": False,
        "from_email": settings.smtp_send_address,  # until they enter their own
        "from_name": "Quel Talent !",  # the organization's
    }


async def test_test_mail_goes_only_to_the_admin(client, admin, setup_data, mail_sender):
    ctx = await _campaign_setup(client, admin, setup_data)
    response = await client.post(
        "/api/v1/mail-campaigns/test",
        headers=admin,
        json={
            "template_id": ctx["template_id"],
            "edition_id": ctx["edition_id"],
            "contact_key": f"attendee:{ctx['people']['Emma']['id']}",
        },
    )
    assert response.status_code == 200, response.text
    assert response.json() == {"sent_to": ADMIN, "subject": "[TEST] Festival 2026 : ton équipe"}
    [mail] = mail_sender.sent
    assert mail.to == ADMIN and "tu es chez les Rouge" in mail.text
    assert mail.from_email == IDENTITY.email


async def test_test_mail_refused_by_the_service_is_a_502(client, admin, setup_data):
    class RefusingSender(ConsoleMailSender):
        async def send(self, mail):
            raise MailSendingError("sender not verified")

    app.dependency_overrides[get_mail_account] = lambda: MailAccount(RefusingSender(), IDENTITY)
    ctx = await _campaign_setup(client, admin, setup_data)
    response = await client.post(
        "/api/v1/mail-campaigns/test",
        headers=admin,
        json={"template_id": ctx["template_id"], "edition_id": ctx["edition_id"]},
    )
    assert response.status_code == 502 and "sender not verified" in response.json()["detail"]


async def test_campaign_freezes_the_rendered_emails(client, admin, setup_data, mail_sender):
    ctx = await _campaign_setup(client, admin, setup_data)
    created = await client.post(
        "/api/v1/mail-campaigns", headers=admin, json=_campaign(ctx, 2, team_ids=[ctx["red"]])
    )
    assert created.status_code == 201, created.text
    campaign = created.json()
    assert campaign["status"] == "queued" and campaign["template_name"] == "Équipes"
    assert campaign["counts"] == {
        "queued": 2,
        "sending": 0,
        "sent": 0,
        "failed": 0,
        "cancelled": 0,
        "total": 2,
    }
    assert campaign["recipient_filter"] == {
        "edition_id": ctx["edition_id"],
        "audience": "ticket_holders",
        "groups": [],
        "team_ids": [ctx["red"]],
        "include_no_team": False,
        "staff": "all",
        "option_titles": [],
        "not_received_series": [],
        "contact_keys": [],
        "states": [],
    }
    assert campaign["series_id"] == campaign["id"]
    assert mail_sender.sent == []  # the background sender sends them

    await client.put(
        f"/api/v1/mail-templates/{ctx['template_id']}", headers=admin, json={**TEMPLATE, "subject": "Autre"}
    )
    await client.delete(f"/api/v1/mail-templates/{ctx['template_id']}", headers=admin)

    detail = (await client.get(f"/api/v1/mail-campaigns/{campaign['id']}", headers=admin)).json()
    assert detail["template_id"] is None and detail["body_source"] == TEMPLATE["body_mjml"]
    assert [(d["full_name"], d["status"]) for d in detail["deliveries"]] == [
        ("Bruno Durand", "queued"),
        ("Emma Moreau", "queued"),
    ]
    assert "html" not in detail["deliveries"][0]
    emma = detail["deliveries"][1]
    content = (
        await client.get(f"/api/v1/mail-campaigns/{campaign['id']}/deliveries/{emma['id']}", headers=admin)
    ).json()
    assert content["subject"] == "Festival 2026 : ton équipe" and "tu es chez les Rouge" in content["text"]
    assert "tu es chez les Rouge" in content["html"]


async def test_same_request_twice_creates_one_campaign(client, admin, setup_data):
    ctx = await _campaign_setup(client, admin, setup_data)
    first = await client.post("/api/v1/mail-campaigns", headers=admin, json=_campaign(ctx, 5))
    second = await client.post("/api/v1/mail-campaigns", headers=admin, json=_campaign(ctx, 5))
    assert first.json()["id"] == second.json()["id"]
    campaigns = (await client.get("/api/v1/mail-campaigns", headers=admin)).json()
    assert len(campaigns) == 1 and campaigns[0]["counts"]["total"] == 5


async def test_campaign_is_refused_when_the_count_changed_or_an_email_cannot_be_written(
    client, admin, setup_data
):
    ctx = await _campaign_setup(client, admin, setup_data)
    changed = await client.post("/api/v1/mail-campaigns", headers=admin, json=_campaign(ctx, 4))
    assert changed.status_code == 409 and "5 au lieu de 4" in changed.json()["detail"]

    strict = (
        await client.post(
            "/api/v1/mail-templates",
            headers=admin,
            json={"name": "Strict", "subject": "x", "body_mjml": mjml("{{ team.name[0] }}")},
        )
    ).json()
    failing = await client.post(
        "/api/v1/mail-campaigns", headers=admin, json={**_campaign(ctx, 5), "template_id": strict["id"]}
    )
    assert failing.status_code == 400 and "3 destinataire(s)" in failing.json()["detail"]

    nobody = await client.post(
        "/api/v1/mail-campaigns", headers=admin, json=_campaign(ctx, 1, option_titles=["Parking"])
    )
    assert nobody.status_code == 400 and nobody.json()["detail"] == "Aucun destinataire"
    assert (await client.get("/api/v1/mail-campaigns", headers=admin)).json() == []


async def _set_delivery_status(
    session_factory, campaign_id: int, status: str, limit: int | None = None
) -> None:
    async with session_factory() as session, session.begin():
        ids = (
            await session.execute(
                select(MailDeliveryORM.id).where(MailDeliveryORM.campaign_id == campaign_id).limit(limit)
            )
        ).scalars()
        await session.execute(
            update(MailDeliveryORM)
            .where(MailDeliveryORM.id.in_(list(ids)))
            .values(status=status, attempts=3, error="boom" if status == "failed" else None)
        )


async def test_retry_requeues_failed_emails(client, admin, setup_data, session_factory):
    ctx = await _campaign_setup(client, admin, setup_data)
    campaign = (await client.post("/api/v1/mail-campaigns", headers=admin, json=_campaign(ctx, 5))).json()
    await _set_delivery_status(session_factory, campaign["id"], "sent", limit=3)
    async with session_factory() as session, session.begin():
        await session.execute(
            update(MailDeliveryORM)
            .where(MailDeliveryORM.campaign_id == campaign["id"], MailDeliveryORM.status == "queued")
            .values(status="failed", attempts=3, error="boom")
        )
        await session.execute(update(MailCampaignORM).values(status="done"))

    retried = (await client.post(f"/api/v1/mail-campaigns/{campaign['id']}/retry", headers=admin)).json()
    assert retried["status"] == "queued"
    assert (retried["counts"]["sent"], retried["counts"]["queued"], retried["counts"]["failed"]) == (3, 2, 0)
    detail = (await client.get(f"/api/v1/mail-campaigns/{campaign['id']}", headers=admin)).json()
    requeued = [d for d in detail["deliveries"] if d["status"] == "queued"]
    assert all(d["attempts"] == 0 and d["error"] is None for d in requeued)


async def test_retry_without_failures_changes_nothing(client, admin, setup_data, session_factory):
    ctx = await _campaign_setup(client, admin, setup_data)
    campaign = (await client.post("/api/v1/mail-campaigns", headers=admin, json=_campaign(ctx, 5))).json()
    await _set_delivery_status(session_factory, campaign["id"], "sent")
    async with session_factory() as session, session.begin():
        await session.execute(update(MailCampaignORM).values(status="done"))
    retried = (await client.post(f"/api/v1/mail-campaigns/{campaign['id']}/retry", headers=admin)).json()
    assert retried["status"] == "done" and retried["counts"]["sent"] == 5


async def test_cancel_stops_the_emails_not_sent_yet(client, admin, setup_data, session_factory):
    ctx = await _campaign_setup(client, admin, setup_data)
    campaign = (await client.post("/api/v1/mail-campaigns", headers=admin, json=_campaign(ctx, 5))).json()
    await _set_delivery_status(session_factory, campaign["id"], "sent", limit=2)
    url = f"/api/v1/mail-campaigns/{campaign['id']}"

    cancelled = (await client.post(f"{url}/cancel", headers=admin)).json()
    assert cancelled["status"] == "cancelled"
    assert (cancelled["counts"]["sent"], cancelled["counts"]["cancelled"], cancelled["counts"]["queued"]) == (
        2,
        3,
        0,
    )
    assert (await client.post(f"{url}/cancel", headers=admin)).status_code == 409
    assert (await client.post(f"{url}/retry", headers=admin)).status_code == 409


async def test_unknown_campaign_or_delivery(client, admin, setup_data):
    ctx = await _campaign_setup(client, admin, setup_data)
    campaign = (await client.post("/api/v1/mail-campaigns", headers=admin, json=_campaign(ctx, 5))).json()
    other = (
        await client.post("/api/v1/mail-campaigns", headers=admin, json=_campaign(ctx, 5, "request-0002"))
    ).json()
    detail = (await client.get(f"/api/v1/mail-campaigns/{campaign['id']}", headers=admin)).json()
    delivery_id = detail["deliveries"][0]["id"]
    assert (
        await client.get(f"/api/v1/mail-campaigns/{other['id']}/deliveries/{delivery_id}", headers=admin)
    ).status_code == 404
    for path in ("", "/retry", "/cancel"):
        method = client.get if not path else client.post
        assert (await method(f"/api/v1/mail-campaigns/999{path}", headers=admin)).status_code == 404


async def test_only_admins_reach_campaigns(client, admin, member, setup_data):
    ctx = await _campaign_setup(client, admin, setup_data)
    assert (await client.get("/api/v1/mail-campaigns", headers=member)).status_code == 403
    assert (
        await client.post("/api/v1/mail-campaigns", headers=member, json=_campaign(ctx, 5))
    ).status_code == 403
    assert (await _summary(client, member, ctx)).status_code == 403
    test_mail = {"template_id": ctx["template_id"], "edition_id": ctx["edition_id"]}
    assert (
        await client.post("/api/v1/mail-campaigns/test", headers=member, json=test_mail)
    ).status_code == 403


# ── Background sending ────────────────────────────────────


class FlakySender(ConsoleMailSender):
    """Refuses the first `failures` emails it is given."""

    def __init__(self, failures: int):
        super().__init__()
        self.failures = failures

    async def send(self, mail):
        if self.failures:
            self.failures -= 1
            raise MailSendingError("Brevo refused the email (500): busy")
        await super().send(mail)


def _processor(app_session_factory, sender, max_attempts: int = 3) -> ProcessDeliveryQueueCommand:
    return ProcessDeliveryQueueCommand(
        SqlAlchemyDeliveryQueue(app_session_factory),
        FixedMailAccounts(sender, IDENTITY),
        max_attempts,
        UnsubscribeLinks("https://qt.example.org"),
    )


async def _queued_campaign(client, admin, setup_data, request_id="request-0001", **filters) -> dict:
    ctx = await _campaign_setup(client, admin, setup_data)
    expected = 2 if filters else 5
    response = await client.post(
        "/api/v1/mail-campaigns", headers=admin, json=_campaign(ctx, expected, request_id, **filters)
    )
    assert response.status_code == 201, response.text
    return {**ctx, "campaign": response.json()}


async def _detail(client, admin, campaign_id: int) -> dict:
    return (await client.get(f"/api/v1/mail-campaigns/{campaign_id}", headers=admin)).json()


async def test_queue_sends_every_email_then_closes_the_campaign(
    client, admin, setup_data, app_session_factory
):
    ctx = await _queued_campaign(client, admin, setup_data)
    sender = ConsoleMailSender()

    assert await _processor(app_session_factory, sender).execute(max_items=10) == 5
    assert await _processor(app_session_factory, sender).execute(max_items=10) == 0

    assert sorted(m.to for m in sender.sent) == [
        "alice@example.org",
        "bruno@example.org",
        "chloe@example.org",
        "chloe@example.org",
        "emma@example.org",
    ]
    emma = next(m for m in sender.sent if m.to == "emma@example.org")
    assert emma.from_email == "asso@example.org" and emma.subject == "Festival 2026 : ton équipe"
    assert "tu es chez les Rouge" in emma.text and "tu es chez les Rouge" in emma.html
    detail = await _detail(client, admin, ctx["campaign"]["id"])
    assert detail["status"] == "done" and detail["counts"]["sent"] == 5
    assert all(d["sent_at"] and d["attempts"] == 1 for d in detail["deliveries"])


async def test_queue_sends_at_most_max_items_and_marks_the_campaign_sending(
    client, admin, setup_data, app_session_factory
):
    ctx = await _queued_campaign(client, admin, setup_data)
    assert await _processor(app_session_factory, ConsoleMailSender()).execute(max_items=2) == 2
    detail = await _detail(client, admin, ctx["campaign"]["id"])
    assert detail["status"] == "sending" and (detail["counts"]["sent"], detail["counts"]["queued"]) == (2, 3)


async def test_refused_email_is_retried_then_fails(client, admin, setup_data, app_session_factory):
    ctx = await _queued_campaign(client, admin, setup_data)
    sender = FlakySender(failures=1)
    await _processor(app_session_factory, sender, max_attempts=2).execute(max_items=10)
    detail = await _detail(client, admin, ctx["campaign"]["id"])
    assert detail["counts"]["sent"] == 5 and len(sender.sent) == 5
    assert sorted(d["attempts"] for d in detail["deliveries"]) == [1, 1, 1, 1, 2]

    always = FlakySender(failures=100)
    other = await client.post("/api/v1/mail-campaigns", headers=admin, json=_campaign(ctx, 5, "request-0002"))
    await _processor(app_session_factory, always, max_attempts=2).execute(max_items=20)
    failed = await _detail(client, admin, other.json()["id"])
    assert failed["status"] == "done" and failed["counts"]["failed"] == 5
    assert all(d["attempts"] == 2 and "busy" in d["error"] for d in failed["deliveries"])

    # the admin retries once Brevo works again
    await client.post(f"/api/v1/mail-campaigns/{other.json()['id']}/retry", headers=admin)
    await _processor(app_session_factory, ConsoleMailSender(), max_attempts=2).execute(max_items=20)
    retried = await _detail(client, admin, other.json()["id"])
    assert retried["status"] == "done" and retried["counts"]["sent"] == 5


async def test_unexpected_sender_error_is_recorded(client, admin, setup_data, app_session_factory):
    class BrokenSender(ConsoleMailSender):
        async def send(self, mail):
            raise RuntimeError("bug")

    ctx = await _queued_campaign(client, admin, setup_data)
    await _processor(app_session_factory, BrokenSender(), max_attempts=1).execute(max_items=10)
    detail = await _detail(client, admin, ctx["campaign"]["id"])
    assert detail["counts"]["failed"] == 5 and "RuntimeError('bug')" in detail["deliveries"][0]["error"]


async def test_cancelled_campaign_is_not_sent(client, admin, setup_data, app_session_factory):
    ctx = await _queued_campaign(client, admin, setup_data)
    await client.post(f"/api/v1/mail-campaigns/{ctx['campaign']['id']}/cancel", headers=admin)
    sender = ConsoleMailSender()
    assert await _processor(app_session_factory, sender).execute(max_items=10) == 0
    assert sender.sent == []
    assert (await _detail(client, admin, ctx["campaign"]["id"]))["status"] == "cancelled"


async def test_email_refused_after_its_campaign_was_cancelled_is_not_requeued(
    client, admin, setup_data, app_session_factory
):
    ctx = await _queued_campaign(client, admin, setup_data)
    queue = SqlAlchemyDeliveryQueue(app_session_factory)
    claimed = await queue.claim_next()
    await client.post(f"/api/v1/mail-campaigns/{ctx['campaign']['id']}/cancel", headers=admin)
    await queue.mark_failed(claimed.delivery.id, "busy", retry=True)
    counts = (await _detail(client, admin, ctx["campaign"]["id"]))["counts"]
    assert (counts["failed"], counts["cancelled"], counts["queued"]) == (1, 4, 0)


async def test_two_claims_never_get_the_same_email(client, admin, setup_data, app_session_factory):
    await _queued_campaign(client, admin, setup_data)
    first, second = SqlAlchemyDeliveryQueue(app_session_factory), SqlAlchemyDeliveryQueue(app_session_factory)
    claimed = [await first.claim_next(), await second.claim_next(), await first.claim_next()]
    assert len({c.delivery.id for c in claimed}) == 3
    assert all(c.delivery.attempts == 1 and c.delivery.html for c in claimed)


async def _claim_at(session_factory, minutes_ago: int, attempts: int = 1) -> None:
    async with session_factory() as session, session.begin():
        first_id = await session.scalar(select(MailDeliveryORM.id).order_by(MailDeliveryORM.id).limit(1))
        await session.execute(
            update(MailDeliveryORM)
            .where(MailDeliveryORM.id == first_id)
            .values(
                status="sending",
                attempts=attempts,
                claimed_at=datetime.now(UTC).replace(tzinfo=None) - timedelta(minutes=minutes_ago),
            )
        )


async def test_email_of_a_stopped_process_is_sent_again(
    client, admin, setup_data, session_factory, app_session_factory
):
    ctx = await _queued_campaign(client, admin, setup_data)
    await _claim_at(session_factory, minutes_ago=10)
    sender = ConsoleMailSender()
    assert await _processor(app_session_factory, sender).execute(max_items=10) == 5
    detail = await _detail(client, admin, ctx["campaign"]["id"])
    assert detail["status"] == "done" and detail["counts"]["sent"] == 5


async def test_email_being_sent_by_another_process_is_left_alone(
    client, admin, setup_data, session_factory, app_session_factory
):
    ctx = await _queued_campaign(client, admin, setup_data)
    await _claim_at(session_factory, minutes_ago=1)
    assert await _processor(app_session_factory, ConsoleMailSender()).execute(max_items=10) == 4
    detail = await _detail(client, admin, ctx["campaign"]["id"])
    assert (
        detail["status"] == "sending" and detail["counts"]["sending"] == 1
    )  # not done while it is in flight


async def test_stopped_email_on_its_last_attempt_fails(
    client, admin, setup_data, session_factory, app_session_factory
):
    ctx = await _queued_campaign(client, admin, setup_data)
    await _claim_at(session_factory, minutes_ago=10, attempts=3)
    await _processor(app_session_factory, ConsoleMailSender(), max_attempts=3).execute(max_items=10)
    detail = await _detail(client, admin, ctx["campaign"]["id"])
    assert (detail["counts"]["sent"], detail["counts"]["failed"]) == (4, 1)
    assert [d["error"] for d in detail["deliveries"] if d["status"] == "failed"] == ["Envoi interrompu"]


async def test_worker_keeps_going_after_an_error_and_stops_cleanly():
    calls = []

    async def process_one() -> int:
        calls.append(len(calls))
        if len(calls) == 2:
            raise RuntimeError("database down")
        return 1

    worker = DeliveryWorker(process_one, interval=0, idle_interval=0)
    worker.start()
    while len(calls) < 4:
        await asyncio.sleep(0.01)
    await worker.stop()
    stopped_at = len(calls)
    await asyncio.sleep(0.02)
    assert stopped_at >= 4 and len(calls) == stopped_at


async def test_app_starts_and_stops_its_background_sender(monkeypatch):
    started = []
    original_start = DeliveryWorker.start

    def start(self):
        started.append(self)
        original_start(self)

    monkeypatch.setattr(settings, "mailing_worker_enabled", True)
    monkeypatch.setattr(DeliveryWorker, "start", start)
    async with app.router.lifespan_context(app):
        await asyncio.sleep(0.01)
        assert len(started) == 1 and started[0]._task is not None
    assert started[0]._task is None
