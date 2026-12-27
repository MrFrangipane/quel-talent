from dataclasses import dataclass, field, replace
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


# A contact with a delivery in one of these statuses received the series, or is about to.
RECEIVED_STATUSES = (DeliveryStatus.SENT, DeliveryStatus.QUEUED, DeliveryStatus.SENDING)


@dataclass
class Delivery:
    """One email of a campaign, rendered when the campaign was created: later template edits change nothing.
    Lists may load it without `html` and `text` (left empty)."""

    contact_key: str  # `invitee:<id>` or `attendee:<id>` (see `RecipientContext`)
    email: str
    full_name: str
    subject: str
    html: str
    text: str
    attendee_id: str | None = None
    invitee_id: int | None = None
    unsubscribe_token: str | None = None  # None for emails created before unsubscribe links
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
    """A template sent to the contacts an admin selected. Keeps a copy of the template as it was. Passes
    sending one template again to people who did not receive it form a series (`series_id`, the id of the
    first pass)."""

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
    series_id: int | None = None  # None before creation: a first pass gets its own id
    deliveries: list[Delivery] = field(default_factory=list)  # only filled on creation

    def cancel(self) -> None:
        if self.status in (CampaignStatus.DONE, CampaignStatus.CANCELLED):
            raise StateConflict("Cette campagne est terminée ou déjà annulée")
        self.status = CampaignStatus.CANCELLED

    def follow_up_filter(self) -> RecipientFilter:
        """The filter of a new pass: the same people, minus who received (or is receiving) the series."""
        assert self.series_id is not None
        return replace(
            self.recipient_filter,
            not_received_series=self.recipient_filter.not_received_series | {self.series_id},
        )

    def reopen_for_retry(self) -> None:
        if self.status == CampaignStatus.CANCELLED:
            raise StateConflict("Cette campagne a été annulée")
        self.status = CampaignStatus.QUEUED


@dataclass(frozen=True)
class ContactDelivery:
    """Who a delivery of a series went to, and where it stands."""

    series_id: int
    contact_key: str
    attendee_id: str | None
    status: DeliveryStatus


# When a contact has several deliveries of one series (passes, retries), the best one tells their status.
_STATUS_RANK = {
    DeliveryStatus.SENT: 4,
    DeliveryStatus.SENDING: 3,
    DeliveryStatus.QUEUED: 2,
    DeliveryStatus.FAILED: 1,
    DeliveryStatus.CANCELLED: 0,
}


def best_statuses(deliveries: list[ContactDelivery]) -> dict[str, dict[int, DeliveryStatus]]:
    """Per contact key, then per series, the best status of their deliveries. A delivery also counts under
    `attendee:<id>` of the ticket holder it went to (who may since be on the invite list)."""
    statuses: dict[str, dict[int, DeliveryStatus]] = {}

    def keep(key: str, delivery: ContactDelivery) -> None:
        by_series = statuses.setdefault(key, {})
        current = by_series.get(delivery.series_id)
        if current is None or _STATUS_RANK[delivery.status] > _STATUS_RANK[current]:
            by_series[delivery.series_id] = delivery.status

    for delivery in deliveries:
        keep(delivery.contact_key, delivery)
        if delivery.attendee_id:
            keep(f"attendee:{delivery.attendee_id}", delivery)
    return statuses


def merge_statuses(*by_series: dict[int, DeliveryStatus]) -> dict[int, DeliveryStatus]:
    merged: dict[int, DeliveryStatus] = {}
    for statuses in by_series:
        for series_id, status in statuses.items():
            current = merged.get(series_id)
            if current is None or _STATUS_RANK[status] > _STATUS_RANK[current]:
                merged[series_id] = status
    return merged


@dataclass(frozen=True)
class MailSeries:
    """The passes of one campaign: the first pass and the ones sent later to who had not received it."""

    id: int  # the id of the first pass
    template_name: str  # as the latest pass sent it
    subject_source: str
    pass_count: int
    first_sent_at: datetime | None
    last_sent_at: datetime | None


def group_series(campaigns: list[Campaign]) -> list[MailSeries]:
    """Campaigns of an occurrence, grouped by series; the most recent series first."""
    passes: dict[int, list[Campaign]] = {}
    for campaign in sorted(campaigns, key=lambda c: c.id or 0):
        passes.setdefault(campaign.series_id or campaign.id or 0, []).append(campaign)
    series = [
        MailSeries(
            id=series_id,
            template_name=items[-1].template_name,
            subject_source=items[-1].subject_source,
            pass_count=len(items),
            first_sent_at=items[0].created_at,
            last_sent_at=items[-1].created_at,
        )
        for series_id, items in passes.items()
    ]
    return sorted(series, key=lambda s: s.id, reverse=True)
