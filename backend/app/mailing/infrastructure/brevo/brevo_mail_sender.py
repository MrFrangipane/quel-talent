import httpx

from app.mailing.domain.services.mail_sender import (
    MailAccountError,
    MailSender,
    MailSendingError,
    OutgoingMail,
)

# Wrong or disabled key, no credit left, account suspended, too many emails: nothing to do with the email.
_ACCOUNT_ERRORS = {401, 402, 403, 429}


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
            error_type = MailAccountError if _is_account_error(response) else MailSendingError
            raise error_type(f"Brevo refused the email ({response.status_code}): {response.text[:500]}")


def _is_account_error(response: httpx.Response) -> bool:
    if response.status_code in _ACCOUNT_ERRORS:
        return True
    try:
        return response.json().get("code") == "not_enough_credits"  # sent with status 400
    except (ValueError, AttributeError):
        return False
