from pathlib import Path

import httpx
import pytest

from app.config import settings
from app.mailing.dependencies import get_mail_sender
from app.mailing.domain.services.html_to_text import html_to_text
from app.mailing.domain.services.mail_renderer import MailRenderingError
from app.mailing.domain.services.mail_sender import MailSendingError, OutgoingMail
from app.mailing.infrastructure.brevo.brevo_mail_sender import BrevoMailSender
from app.mailing.infrastructure.console.console_mail_sender import ConsoleMailSender
from app.mailing.infrastructure.rendering.sandboxed_jinja_renderer import SandboxedJinjaRenderer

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
