from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import defer

from app.mailing.domain.models.campaign import (
    Campaign,
    CampaignStatus,
    Delivery,
    DeliveryCounts,
    DeliveryStatus,
)
from app.mailing.domain.models.recipient_filter import RecipientFilter, StaffFilter
from app.mailing.domain.repositories.campaign_repository import (
    DuplicateCampaignRequest,
    MailCampaignRepository,
)
from app.mailing.infrastructure.persistence.sqlalchemy_mailing_orm import MailCampaignORM, MailDeliveryORM


class SqlAlchemyMailCampaignRepository(MailCampaignRepository):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def create_campaign(self, campaign: Campaign) -> Campaign:
        orm = MailCampaignORM(
            occurrence_id=campaign.occurrence_id,
            template_id=campaign.template_id,
            template_name=campaign.template_name,
            subject_source=campaign.subject_source,
            body_source=campaign.body_source,
            recipient_filter=_filter_to_dict(campaign.recipient_filter),
            created_by_email=campaign.created_by_email,
            client_request_id=campaign.client_request_id,
            status=campaign.status.value,
        )
        try:
            # Savepoint: a concurrent request with the same id only undoes this insert, not the request.
            async with self._session.begin_nested():
                self._session.add(orm)
                await self._session.flush()
                self._session.add_all(
                    MailDeliveryORM(
                        campaign_id=orm.id,
                        attendee_id=d.attendee_id,
                        email=d.email,
                        full_name=d.full_name,
                        subject=d.subject,
                        html=d.html,
                        text=d.text,
                        status=d.status.value,
                        attempts=d.attempts,
                    )
                    for d in campaign.deliveries
                )
                await self._session.flush()
        except IntegrityError as error:
            raise DuplicateCampaignRequest(campaign.client_request_id) from error
        await self._session.refresh(orm)
        return _to_campaign(orm)

    async def update_campaign_status(self, campaign: Campaign) -> None:
        await self._session.execute(
            update(MailCampaignORM)
            .where(MailCampaignORM.id == campaign.id)
            .values(status=campaign.status.value)
        )

    async def find_campaign(self, campaign_id: int) -> Campaign | None:
        orm = await self._session.get(MailCampaignORM, campaign_id)
        return _to_campaign(orm) if orm else None

    async def find_campaign_by_request(self, client_request_id: str) -> Campaign | None:
        query = select(MailCampaignORM).where(MailCampaignORM.client_request_id == client_request_id)
        orm = (await self._session.execute(query)).scalar_one_or_none()
        return _to_campaign(orm) if orm else None

    async def get_all_campaigns(self) -> list[Campaign]:
        query = select(MailCampaignORM).order_by(MailCampaignORM.created_at.desc(), MailCampaignORM.id.desc())
        return [_to_campaign(orm) for orm in (await self._session.execute(query)).scalars()]

    async def count_deliveries(self, campaign_ids: list[int]) -> dict[int, DeliveryCounts]:
        if not campaign_ids:
            return {}
        query = (
            select(MailDeliveryORM.campaign_id, MailDeliveryORM.status, func.count())
            .where(MailDeliveryORM.campaign_id.in_(campaign_ids))
            .group_by(MailDeliveryORM.campaign_id, MailDeliveryORM.status)
        )
        counts: dict[int, dict[str, int]] = {campaign_id: {} for campaign_id in campaign_ids}
        for campaign_id, status, count in await self._session.execute(query):
            counts[campaign_id][status] = count
        return {campaign_id: DeliveryCounts(**by_status) for campaign_id, by_status in counts.items()}

    async def get_deliveries(self, campaign_id: int) -> list[Delivery]:
        query = (
            select(MailDeliveryORM)
            .options(defer(MailDeliveryORM.html), defer(MailDeliveryORM.text))
            .where(MailDeliveryORM.campaign_id == campaign_id)
            .order_by(MailDeliveryORM.full_name, MailDeliveryORM.id)
        )
        return [
            delivery_from_orm(orm, with_content=False)
            for orm in (await self._session.execute(query)).scalars()
        ]

    async def find_delivery(self, campaign_id: int, delivery_id: int) -> Delivery | None:
        orm = await self._session.get(MailDeliveryORM, delivery_id)
        if orm is None or orm.campaign_id != campaign_id:
            return None
        return delivery_from_orm(orm, with_content=True)

    async def requeue_failed_deliveries(self, campaign_id: int) -> int:
        return await self._move(
            campaign_id, DeliveryStatus.FAILED, DeliveryStatus.QUEUED, attempts=0, error=None, claimed_at=None
        )

    async def cancel_queued_deliveries(self, campaign_id: int) -> int:
        return await self._move(campaign_id, DeliveryStatus.QUEUED, DeliveryStatus.CANCELLED)

    async def _move(
        self, campaign_id: int, source: DeliveryStatus, target: DeliveryStatus, **values: Any
    ) -> int:
        result = await self._session.execute(
            update(MailDeliveryORM)
            .where(MailDeliveryORM.campaign_id == campaign_id, MailDeliveryORM.status == source.value)
            .values(status=target.value, **values)
        )
        return result.rowcount


# ── Mappers ───────────────────────────────────────────────
def _filter_to_dict(recipient_filter: RecipientFilter) -> dict:
    return {
        "team_ids": sorted(recipient_filter.team_ids),
        "include_no_team": recipient_filter.include_no_team,
        "staff": recipient_filter.staff.value,
        "option_titles": sorted(recipient_filter.option_titles),
    }


def _filter_from_dict(occurrence_id: int, data: dict) -> RecipientFilter:
    return RecipientFilter(
        occurrence_id=occurrence_id,
        team_ids=frozenset(data.get("team_ids", [])),
        include_no_team=bool(data.get("include_no_team", False)),
        staff=StaffFilter(data.get("staff", StaffFilter.ALL.value)),
        option_titles=frozenset(data.get("option_titles", [])),
    )


def _to_campaign(orm: MailCampaignORM) -> Campaign:
    return Campaign(
        id=orm.id,
        occurrence_id=orm.occurrence_id,
        template_id=orm.template_id,
        template_name=orm.template_name,
        subject_source=orm.subject_source,
        body_source=orm.body_source,
        recipient_filter=_filter_from_dict(orm.occurrence_id, orm.recipient_filter),
        created_by_email=orm.created_by_email,
        client_request_id=orm.client_request_id,
        status=CampaignStatus(orm.status),
        created_at=orm.created_at,
    )


def delivery_from_orm(orm: MailDeliveryORM, with_content: bool) -> Delivery:
    return Delivery(
        id=orm.id,
        campaign_id=orm.campaign_id,
        attendee_id=orm.attendee_id,
        email=orm.email,
        full_name=orm.full_name,
        subject=orm.subject,
        html=orm.html if with_content else "",
        text=orm.text if with_content else "",
        status=DeliveryStatus(orm.status),
        error=orm.error,
        attempts=orm.attempts,
        claimed_at=orm.claimed_at,
        sent_at=orm.sent_at,
    )
