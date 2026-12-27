from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum

from app.mailing.domain.models.recipient_filter import RecipientFilter
from app.shared.domain.errors import StateConflict


class CampaignStatus(StrEnum):
    QUEUED = "queued"  # waiting for the background sender
    SENDING = "sending"
    DONE = "done"  # nothing left to send (some deliveries may have failed)
    CANCELLED = "cancelled"


class DeliveryStatus(StrEnum):
    QUEUED = "queued"
    SENDING = "sending"
    SENT = "sent"
    FAILED = "failed"  # after the last attempt
    CANCELLED = "cancelled"  # the campaign was cancelled before it was sent


@dataclass
class Delivery:
    """One email of a campaign, rendered when the campaign was created: later template edits change nothing.
    Lists may load it without `html` and `text` (left empty)."""

    attendee_id: str
    email: str
    full_name: str
    subject: str
    html: str
    text: str
    status: DeliveryStatus = DeliveryStatus.QUEUED
    error: str | None = None
    attempts: int = 0
    claimed_at: datetime | None = None
    sent_at: datetime | None = None
    campaign_id: int | None = None
    id: int | None = None


@dataclass(frozen=True)
class DeliveryCounts:
    queued: int = 0
    sending: int = 0
    sent: int = 0
    failed: int = 0
    cancelled: int = 0

    @property
    def total(self) -> int:
        return self.queued + self.sending + self.sent + self.failed + self.cancelled


@dataclass
class Campaign:
    """A template sent to the attendees an admin selected. Keeps a copy of the template as it was."""

    occurrence_id: int
    template_id: int | None  # None once the template is deleted
    template_name: str
    subject_source: str
    body_source: str
    recipient_filter: RecipientFilter
    created_by_email: str
    client_request_id: str  # sent by the browser: the same request twice creates one campaign
    status: CampaignStatus = CampaignStatus.QUEUED
    created_at: datetime | None = None
    id: int | None = None
    deliveries: list[Delivery] = field(default_factory=list)  # only filled on creation

    def cancel(self) -> None:
        if self.status in (CampaignStatus.DONE, CampaignStatus.CANCELLED):
            raise StateConflict("Cette campagne est terminée ou déjà annulée")
        self.status = CampaignStatus.CANCELLED

    def reopen_for_retry(self) -> None:
        if self.status == CampaignStatus.CANCELLED:
            raise StateConflict("Cette campagne a été annulée")
        self.status = CampaignStatus.QUEUED
