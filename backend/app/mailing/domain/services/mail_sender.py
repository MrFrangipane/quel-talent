from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass(frozen=True)
class MailIdentity:
    """Who campaign emails come from."""

    email: str
    name: str


@dataclass(frozen=True)
class OutgoingMail:
    from_email: str
    from_name: str
    to: str
    subject: str
    html: str
    text: str
    headers: dict[str, str] = field(default_factory=dict)  # e.g. List-Unsubscribe


class MailSendingError(Exception):
    """The email service refused or could not take the email. The message says why, for the delivery
    history."""


class MailSender(ABC):
    """Sends one campaign email."""

    name: str  # shown to admins: which service sends the emails
    delivers: bool  # False: the emails are only logged, nobody receives them

    @abstractmethod
    async def send(self, mail: OutgoingMail) -> None:
        """Send the email. Raises `MailSendingError` on failure."""
