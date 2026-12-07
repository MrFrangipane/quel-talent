from dataclasses import dataclass, field
from enum import StrEnum


@dataclass(frozen=True)
class EmailAuthor:
    email: str
    name: str


@dataclass(frozen=True)
class EmailTemplate:
    """A campaign template: subject, HTML body (pseudo-markdown allowed) and plain-text body, each a
    template string with `{{ variables }}`."""

    name: str
    subject: str
    html_body: str
    text_body: str


class DeliveryStatus(StrEnum):
    SENT = "sent"
    FAILED = "failed"


@dataclass(frozen=True)
class Delivery:
    recipient: str
    status: DeliveryStatus
    error: str | None = None


@dataclass
class MailingReport:
    template_name: str
    deliveries: list[Delivery] = field(default_factory=list)

    @property
    def sent_count(self) -> int:
        return sum(1 for d in self.deliveries if d.status == DeliveryStatus.SENT)

    @property
    def failed_count(self) -> int:
        return sum(1 for d in self.deliveries if d.status == DeliveryStatus.FAILED)
