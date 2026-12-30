from app.mailing.application.dto.mailing_dto import (
    MailCampaignDetailResponse,
    MailCampaignResponse,
    MailDeliveryContentResponse,
    to_campaign_response,
    to_delivery_response,
)
from app.mailing.domain.repositories.campaign_repository import MailCampaignRepository
from app.shared.domain.errors import NotFound


class GetMailCampaignsQuery:
    def __init__(self, repo: MailCampaignRepository):
        self._repo = repo

    async def execute(self) -> list[MailCampaignResponse]:
        campaigns = await self._repo.get_all_campaigns()
        counts = await self._repo.count_deliveries([c.id for c in campaigns])
        passes = await self._repo.pass_numbers(campaigns)
        return [to_campaign_response(c, counts[c.id], passes.get(c.id, 1)) for c in campaigns]


class GetMailCampaignQuery:
    def __init__(self, repo: MailCampaignRepository):
        self._repo = repo

    async def execute(self, campaign_id: int) -> MailCampaignDetailResponse:
        campaign = await self._repo.find_campaign(campaign_id)
        if campaign is None:
            raise NotFound("Campaign not found")
        counts = await self._repo.count_deliveries([campaign_id])
        passes = await self._repo.pass_numbers([campaign])
        return MailCampaignDetailResponse(
            **to_campaign_response(campaign, counts[campaign_id], passes.get(campaign_id, 1)).model_dump(),
            body_source=campaign.body_source,
            deliveries=[to_delivery_response(d) for d in await self._repo.get_deliveries(campaign_id)],
        )


class GetMailDeliveryQuery:
    """One email as it was sent (or will be)."""

    def __init__(self, repo: MailCampaignRepository):
        self._repo = repo

    async def execute(self, campaign_id: int, delivery_id: int) -> MailDeliveryContentResponse:
        delivery = await self._repo.find_delivery(campaign_id, delivery_id)
        if delivery is None:
            raise NotFound("Delivery not found")
        return MailDeliveryContentResponse(
            **to_delivery_response(delivery).model_dump(),
            subject=delivery.subject,
            html=delivery.html,
            text=delivery.text,
        )
