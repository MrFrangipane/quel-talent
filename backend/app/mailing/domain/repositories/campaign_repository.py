from abc import ABC, abstractmethod

from app.mailing.domain.models.campaign import Campaign, Delivery, DeliveryCounts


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
