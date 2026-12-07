import logging

import httpx

from app.mailing.domain.models.mailing import EmailAuthor
from app.mailing.domain.services.mailing_ports import MailSender, SubscriberDirectory

_logger = logging.getLogger(__name__)


class BrevoGateway(SubscriberDirectory, MailSender):
    """Brevo (ex-Sendinblue) REST API v3: contacts and transactional emails."""

    def __init__(self, host: str, api_key: str):
        self._host = host.rstrip("/")
        self._headers = {"api-key": api_key, "accept": "application/json"}

    async def list_subscribers(self) -> list[str]:
        emails: list[str] = []
        offset = 0
        async with httpx.AsyncClient(timeout=30, headers=self._headers) as http:
            while True:
                response = await http.get(f"{self._host}/contacts", params={"limit": 100, "offset": offset})
                response.raise_for_status()
                contacts = response.json().get("contacts") or []
                if not contacts:
                    break
                emails += [c["email"] for c in contacts if c.get("email") and not c.get("emailBlacklisted")]
                offset += len(contacts)
        return emails

    async def subscribe(self, email: str) -> bool:
        async with httpx.AsyncClient(timeout=30, headers=self._headers) as http:
            response = await http.post(f"{self._host}/contacts", json={"email": email})
        if response.status_code == 400 and "duplicate" in response.text.lower():
            return False
        response.raise_for_status()
        return True

    async def send(self, author: EmailAuthor, recipient: str, subject: str, html: str, text: str) -> None:
        async with httpx.AsyncClient(timeout=30, headers=self._headers) as http:
            response = await http.post(
                f"{self._host}/smtp/email",
                json={
                    "sender": {"email": author.email, "name": author.name},
                    "to": [{"email": recipient}],
                    "subject": subject,
                    "htmlContent": html,
                    "textContent": text,
                },
            )
        response.raise_for_status()
