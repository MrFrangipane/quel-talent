from abc import ABC, abstractmethod
from datetime import timedelta

from app.mailing.domain.models.campaign import Delivery


class DeliveryQueue(ABC):
    """The emails waiting to be sent, shared by every process of the app. Each method is its own short
    transaction, saved before it returns: an email is marked as being sent before it goes out, so two
    processes never send the same one, and nothing holds a database connection while an email is sent."""

    @abstractmethod
    async def release_stale_claims(self, older_than: timedelta, max_attempts: int) -> int:
        """Emails still marked as being sent after `older_than` (their process stopped) go back to the queue,
        or fail when they used their last attempt. Returns how many."""

    @abstractmethod
    async def claim_next(self) -> Delivery | None:
        """Mark the oldest queued email of a campaign that is not cancelled as being sent (one more attempt)
        and return it with its content. None when nothing is waiting."""

    @abstractmethod
    async def mark_sent(self, delivery_id: int) -> None:
        """The email service accepted the email."""

    @abstractmethod
    async def mark_failed(self, delivery_id: int, error: str, retry: bool) -> None:
        """The email service refused it: back to the queue when `retry` (unless the campaign was cancelled
        meanwhile), failed otherwise."""

    @abstractmethod
    async def complete_finished_campaigns(self) -> int:
        """Campaigns with nothing left to send become done. Returns how many."""
