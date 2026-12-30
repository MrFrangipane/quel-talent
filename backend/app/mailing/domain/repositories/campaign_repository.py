from abc import ABC, abstractmethod

from app.mailing.domain.models.campaign import Campaign, ContactDelivery, Delivery, DeliveryCounts


class DuplicateCampaignRequest(Exception):
    """Another campaign was created with the same `client_request_id` at the same moment."""


class MailCampaignRepository(ABC):
    @abstractmethod
    async def create_campaign(self, campaign: Campaign) -> Campaign:
        """Insert the campaign and its deliveries. Raises `DuplicateCampaignRequest`."""

    @abstractmethod
    async def update_campaign_status(self, campaign: Campaign) -> None:
        """Save `campaign.status`."""

    @abstractmethod
    async def find_campaign(self, campaign_id: int) -> Campaign | None:
        """Return a campaign, without its deliveries."""

    @abstractmethod
    async def find_campaign_by_request(self, client_request_id: str) -> Campaign | None:
        """Return the campaign created by this browser request, if any."""

    @abstractmethod
    async def get_all_campaigns(self) -> list[Campaign]:
        """Every campaign, newest first, without deliveries."""

    @abstractmethod
    async def count_deliveries(self, campaign_ids: list[int]) -> dict[int, DeliveryCounts]:
        """Deliveries per status, for each campaign."""

    @abstractmethod
    async def get_deliveries(self, campaign_id: int) -> list[Delivery]:
        """Deliveries of a campaign ordered by name, without `html` and `text`."""

    @abstractmethod
    async def find_delivery(self, campaign_id: int, delivery_id: int) -> Delivery | None:
        """One delivery with its content."""

    @abstractmethod
    async def requeue_failed_deliveries(self, campaign_id: int) -> int:
        """Failed deliveries go back to the queue with their attempts reset. Returns how many."""

    @abstractmethod
    async def cancel_queued_deliveries(self, campaign_id: int) -> int:
        """Queued deliveries become cancelled. Returns how many."""

    @abstractmethod
    async def received_contact_keys(self, series_ids: set[int]) -> set[str]:
        """Contacts with a delivery of these series that was sent, or is queued or being sent: their contact
        keys, plus `attendee:<id>` of the ticket holder each went to (who may since be on the invite list)."""

    @abstractmethod
    async def lock_series(self, series_ids: set[int]) -> None:
        """Until the transaction ends, other passes of these series wait (PostgreSQL row locks; SQLite
        already lets one writer at a time)."""

    @abstractmethod
    async def get_edition_campaigns(self, edition_id: int) -> list[Campaign]:
        """Every campaign of an edition, oldest first."""

    @abstractmethod
    async def pass_numbers(self, campaigns: list[Campaign]) -> dict[int, int]:
        """Per campaign id, its rank in its series (1 for the first pass)."""

    @abstractmethod
    async def get_contact_deliveries(self, edition_id: int) -> list[ContactDelivery]:
        """Every delivery of the edition's campaigns, without content."""

    @abstractmethod
    async def open_unsubscribe_link(self, token: str) -> Delivery | None:
        """The email whose unsubscribe link carries this token, without content, whatever its organization:
        the rest of the request then works for that one."""
