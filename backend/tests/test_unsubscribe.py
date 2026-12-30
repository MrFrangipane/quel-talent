"""Unsubscribe links in campaign emails, the public routes they lead to, and the admin suppression list."""

from sqlalchemy import select

from app.config import settings
from app.mailing.application.commands.process_delivery_queue import ProcessDeliveryQueueCommand
from app.mailing.domain.services.mail_sender import MailIdentity
from app.mailing.domain.services.unsubscribe_links import UnsubscribeLinks
from app.mailing.infrastructure.console.console_mail_sender import ConsoleMailSender
from app.mailing.infrastructure.persistence.sqlalchemy_delivery_queue import SqlAlchemyDeliveryQueue
from app.mailing.infrastructure.persistence.sqlalchemy_mailing_orm import MailDeliveryORM
from tests.conftest import FixedMailAccounts, mjml

TEMPLATE = {"name": "Infos", "subject": "Infos", "body_mjml": mjml("<p>Salut {{ first_name }}</p>")}
HOME = settings.home_url.rstrip("/")


async def _campaign(client, admin, setup_data, session_factory) -> dict[str, MailDeliveryORM]:
    """A campaign to the 5 demo ticket holders; their deliveries by name."""
    template = (await client.post("/api/v1/mail-templates", headers=admin, json=TEMPLATE)).json()
    response = await client.post(
        "/api/v1/mail-campaigns",
        headers=admin,
        json={
            "recipient_filter": {"edition_id": setup_data["edition_id"]},
            "template_id": template["id"],
            "expected_recipient_count": 5,
            "client_request_id": "request-unsubscribe",
        },
    )
    assert response.status_code == 201, response.text
    async with session_factory() as session:
        deliveries = (await session.execute(select(MailDeliveryORM))).scalars()
        return {d.full_name: d for d in deliveries}


async def test_every_email_carries_its_own_unsubscribe_link(
    client, admin, setup_data, session_factory, app_session_factory
):
    deliveries = await _campaign(client, admin, setup_data, session_factory)
    tokens = {d.unsubscribe_token for d in deliveries.values()}
    assert len(tokens) == 5 and all(token and len(token) >= 40 for token in tokens)
    emma = deliveries["Emma Moreau"]
    assert f'href="{HOME}/unsubscribe/{emma.unsubscribe_token}"' in emma.html
    assert "Ne plus recevoir ces emails" in emma.html and "Ne plus recevoir ces emails" in emma.text

    sender = ConsoleMailSender()
    queue = SqlAlchemyDeliveryQueue(app_session_factory)
    links = UnsubscribeLinks(settings.home_url)
    accounts = FixedMailAccounts(sender, MailIdentity("noreply@x.org", "X"))
    await ProcessDeliveryQueueCommand(queue, accounts, 3, links).execute(10)
    sent = {mail.to: mail for mail in sender.sent}
    assert sent["emma@example.org"].headers == {
        "List-Unsubscribe": f"<{HOME}/api/v1/public/unsubscribe/{emma.unsubscribe_token}>",
        "List-Unsubscribe-Post": "List-Unsubscribe=One-Click",
    }


async def test_previews_and_test_emails_show_an_example_link(client, admin, setup_data):
    preview = (
        await client.post(
            "/api/v1/mail-templates/preview",
            headers=admin,
            json={
                "subject": "x",
                "body_mjml": mjml("<p>x</p>"),
                "edition_id": setup_data["edition_id"],
            },
        )
    ).json()
    assert f'href="{HOME}/unsubscribe/exemple"' in preview["html"]


async def test_unsubscribing_through_the_link(client, admin, setup_data, session_factory):
    deliveries = await _campaign(client, admin, setup_data, session_factory)
    url = f"/api/v1/public/unsubscribe/{deliveries['Emma Moreau'].unsubscribe_token}"

    before = (await client.get(url)).json()
    assert (before["email_masked"], before["unsubscribed"]) == ("e***@example.org", False)
    assert before["organization"]["name"] == "Quel Talent !"  # whose emails they stop
    after = (await client.post(url)).json()
    assert (after["email_masked"], after["unsubscribed"]) == ("e***@example.org", True)
    assert (await client.get(url)).json()["unsubscribed"] is True
    assert (await client.post(url)).status_code == 200  # twice is fine

    suppressions = (await client.get("/api/v1/mail-suppressions", headers=admin)).json()
    assert [(s["email"], s["reason"]) for s in suppressions] == [("emma@example.org", "unsubscribed")]
    summary = await client.post(
        "/api/v1/mail-campaigns/recipients-summary",
        headers=admin,
        json={"recipient_filter": {"edition_id": setup_data["edition_id"]}, "template_id": 1},
    )
    assert summary.json()["excluded_unsubscribed"] == 1


async def test_mail_clients_one_click(client, admin, setup_data, session_factory):
    deliveries = await _campaign(client, admin, setup_data, session_factory)
    response = await client.post(
        f"/api/v1/public/unsubscribe/{deliveries['Bruno Durand'].unsubscribe_token}",
        content="List-Unsubscribe=One-Click",
        headers={"content-type": "application/x-www-form-urlencoded"},
    )
    assert response.status_code == 200 and response.json()["unsubscribed"]


async def test_unknown_links_are_refused_and_limited(client):
    response = await client.get("/api/v1/public/unsubscribe/not-a-token")
    assert response.status_code == 404 and response.json()["detail"] == "Ce lien n'est pas valide"
    assert (await client.post("/api/v1/public/unsubscribe/exemple")).status_code == 404
    statuses = [(await client.get(f"/api/v1/public/unsubscribe/guess-{i}")).status_code for i in range(12)]
    assert statuses[-1] == 429


async def test_admins_manage_the_suppression_list(client, admin, member):
    added = await client.post("/api/v1/mail-suppressions", headers=admin, json={"email": " Ada@Example.org "})
    assert added.status_code == 201, added.text
    assert (added.json()["email"], added.json()["reason"]) == ("ada@example.org", "admin")
    again = await client.post("/api/v1/mail-suppressions", headers=admin, json={"email": "ada@example.org"})
    assert again.status_code == 201
    assert len((await client.get("/api/v1/mail-suppressions", headers=admin)).json()) == 1
    invalid = await client.post("/api/v1/mail-suppressions", headers=admin, json={"email": "ada@"})
    assert invalid.status_code == 400

    assert (
        await client.delete("/api/v1/mail-suppressions/ADA@example.org", headers=admin)
    ).status_code == 204
    assert (
        await client.delete("/api/v1/mail-suppressions/ada@example.org", headers=admin)
    ).status_code == 404
    assert (await client.get("/api/v1/mail-suppressions", headers=member)).status_code == 403
