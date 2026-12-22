import logging
import smtplib
from email.message import EmailMessage as MimeMessage

from anyio import to_thread

from app.shared.domain.services.email_sender import EmailMessage, EmailSender

_logger = logging.getLogger(__name__)


class SmtpEmailSender(EmailSender):
    """Sends emails through an SMTP server using STARTTLS."""

    def __init__(self, host: str, port: int, username: str, password: str, send_address: str):
        self._host = host
        self._port = port
        self._username = username
        self._password = password
        self._send_address = send_address

    @property
    def send_address(self) -> str:
        return self._send_address

    async def send(self, message: EmailMessage) -> None:
        await to_thread.run_sync(self._send_blocking, message)

    def _send_blocking(self, message: EmailMessage) -> None:
        mime = MimeMessage()
        mime["Subject"] = message.subject
        mime["From"] = self._send_address
        mime["To"] = ", ".join(message.recipients)
        mime.add_alternative(message.html, subtype="html")

        for attachment in message.attachments:
            maintype, _, subtype = attachment.mime_type.partition("/")
            mime.add_attachment(
                attachment.content,
                maintype=maintype,
                subtype=subtype or "octet-stream",
                filename=attachment.filename,
            )

        _logger.info("Sending email '%s' to %s", message.subject, message.recipients)
        with smtplib.SMTP(self._host, self._port, timeout=30) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            if self._username:
                server.login(self._username, self._password)
            server.send_message(mime)
