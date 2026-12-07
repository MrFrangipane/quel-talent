import logging

from app.shared.domain.services.email_sender import EmailMessage, EmailSender

_logger = logging.getLogger(__name__)


class ConsoleEmailSender(EmailSender):
    """Development adapter: logs emails instead of sending them. Keeps the last messages for tests."""

    def __init__(self, send_address: str):
        self._send_address = send_address
        self.sent: list[EmailMessage] = []

    @property
    def send_address(self) -> str:
        return self._send_address

    async def send(self, message: EmailMessage) -> None:
        self.sent.append(message)
        _logger.warning(
            "SMTP not configured, email NOT sent: subject='%s' recipients=%s attachments=%s",
            message.subject,
            message.recipients,
            [a.filename for a in message.attachments],
        )
