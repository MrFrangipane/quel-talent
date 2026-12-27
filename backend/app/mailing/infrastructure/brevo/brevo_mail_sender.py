import httpx

from app.mailing.domain.services.mail_sender import MailSender, MailSendingError, OutgoingMail


class BrevoMailSender(MailSender):
    """Brevo (ex-Sendinblue) REST API v3, transactional emails."""

    name = "Brevo"
    delivers = True

    def __init__(self, host: str, api_key: str):
        self._url = f"{host.rstrip('/')}/smtp/email"
        self._headers = {"api-key": api_key, "accept": "application/json"}

    async def send(self, mail: OutgoingMail) -> None:
        payload = {
            "sender": {"email": mail.from_email, "name": mail.from_name},
            "to": [{"email": mail.to}],
            "subject": mail.subject,
            "htmlContent": mail.html,
            "textContent": mail.text,
        }
        if mail.headers:
            payload["headers"] = dict(mail.headers)
        try:
            async with httpx.AsyncClient(timeout=30, headers=self._headers) as http:
                response = await http.post(self._url, json=payload)
        except httpx.HTTPError as error:
            raise MailSendingError(f"Brevo unreachable: {error}") from error
        if response.is_error:
            raise MailSendingError(f"Brevo refused the email ({response.status_code}): {response.text[:500]}")
