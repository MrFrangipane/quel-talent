import logging

from app.shared.domain.services.email_sender import EmailMessage, EmailSender

_logger = logging.getLogger(__name__)


class UnsentEmailSender(EmailSender):
    """For the sandboxes: their members may be fictional, and anyone may write anything there."""

    def __init__(self, send_address: str):
        self._send_address = send_address

    @property
    def send_address(self) -> str:
        return self._send_address

    async def send(self, message: EmailMessage) -> None:
        _logger.info("Sandbox, email NOT sent: subject='%s'", message.subject)
