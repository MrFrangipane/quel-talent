from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass(frozen=True)
class EmailAttachment:
    filename: str
    content: bytes
    mime_type: str = "application/octet-stream"


@dataclass(frozen=True)
class EmailMessage:
    subject: str
    html: str
    recipients: list[str]
    attachments: list[EmailAttachment] = field(default_factory=list)


class EmailSender(ABC):
    """Port for transactional email delivery (shared kernel: several contexts send emails)."""

    @abstractmethod
    async def send(self, message: EmailMessage) -> None:
        """Deliver the message. Raises on failure."""

    @property
    @abstractmethod
    def send_address(self) -> str:
        """Address emails are sent from."""
