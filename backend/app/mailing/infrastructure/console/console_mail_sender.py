import logging

from app.mailing.domain.services.mail_sender import MailSender, OutgoingMail

_logger = logging.getLogger(__name__)


class ConsoleMailSender(MailSender):
    """Development adapter, used when Brevo is not configured: logs emails instead of sending them. Keeps
    them for tests."""

    name = "Console"
    delivers = False

    def __init__(self) -> None:
        self.sent: list[OutgoingMail] = []

    async def send(self, mail: OutgoingMail) -> None:
        self.sent.append(mail)
        _logger.warning(
            "Brevo not configured, email NOT sent: subject='%s' to=%s unsubscribe=%s",
            mail.subject,
            mail.to,
            mail.headers.get("List-Unsubscribe", "-"),
        )
