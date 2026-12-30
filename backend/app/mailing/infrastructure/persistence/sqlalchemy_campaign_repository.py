from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import defer

from app.mailing.domain.models.campaign import (
    RECEIVED_STATUSES,
    Campaign,
    CampaignStatus,
    ContactDelivery,
    Delivery,
    DeliveryCounts,
    DeliveryStatus,
)
from app.mailing.domain.models.recipient import attendee_contact_key
from app.mailing.domain.models.recipient_filter import AudienceKind, RecipientFilter, StaffFilter
from app.mailing.domain.repositories.campaign_repository import (
    DuplicateCampaignRequest,
    MailCampaignRepository,
)
from app.mailing.infrastructure.persistence.sqlalchemy_mailing_orm import MailCampaignORM, MailDeliveryORM
from app.shared.persistence.organization_scope import enter_organization, every_organization


class SqlAlchemyMailCampaignRepository(MailCampaignRepository):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def create_campaign(self, campaign: Campaign) -> Campaign:
        orm = MailCampaignORM(
            edition_id=campaign.edition_id,
            template_id=campaign.template_id,
            template_name=campaign.template_name,
            subject_source=campaign.subject_source,
            body_source=campaign.body_source,
            recipient_filter=_filter_to_dict(campaign.recipient_filter),
            created_by_email=campaign.created_by_email,
            client_request_id=campaign.client_request_id,
            status=campaign.status.value,
            series_id=campaign.series_id or 0,  # a first pass gets its own id below
        )
        try:
            # Savepoint: a concurrent request with the same id only undoes this insert, not the request.
            async with self._session.begin_nested():
                self._session.add(orm)
                await self._session.flush()
                if not orm.series_id:
                    orm.series_id = orm.id
                self._session.add_all(
                    MailDeliveryORM(
                        campaign_id=orm.id,
                        contact_key=d.contact_key,
                        attendee_id=d.attendee_id,
                        invitee_id=d.invitee_id,
                        unsubscribe_token=d.unsubscribe_token,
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

    async def received_contact_keys(self, series_ids: set[int]) -> set[str]:
        if not series_ids:
            return set()
        result = await self._session.execute(
            select(MailDeliveryORM.contact_key, MailDeliveryORM.attendee_id)
            .join(MailCampaignORM, MailCampaignORM.id == MailDeliveryORM.campaign_id)
            .where(
                MailCampaignORM.series_id.in_(sorted(series_ids)),
                MailDeliveryORM.status.in_([s.value for s in RECEIVED_STATUSES]),
            )
            .distinct()
        )
        keys: set[str] = set()
        for contact_key, attendee_id in result.all():
            keys.add(contact_key)
            if attendee_id:
                keys.add(attendee_contact_key(attendee_id))
        return keys

    async def lock_series(self, series_ids: set[int]) -> None:
        if series_ids:
            await self._session.execute(
                select(MailCampaignORM.id)
                .where(MailCampaignORM.id.in_(sorted(series_ids)))
                .order_by(MailCampaignORM.id)
                .with_for_update()
            )

    async def get_edition_campaigns(self, edition_id: int) -> list[Campaign]:
        query = (
            select(MailCampaignORM)
            .where(MailCampaignORM.edition_id == edition_id)
            .order_by(MailCampaignORM.id)
        )
        return [_to_campaign(orm) for orm in (await self._session.execute(query)).scalars()]

    async def pass_numbers(self, campaigns: list[Campaign]) -> dict[int, int]:
        series_ids = sorted({c.series_id for c in campaigns if c.series_id is not None})
        if not series_ids:
            return {}
        result = await self._session.execute(
            select(MailCampaignORM.id, MailCampaignORM.series_id)
            .where(MailCampaignORM.series_id.in_(series_ids))
            .order_by(MailCampaignORM.id)
        )
        numbers: dict[int, int] = {}
        seen: dict[int, int] = {}
        for campaign_id, series_id in result.all():
            seen[series_id] = seen.get(series_id, 0) + 1
            numbers[campaign_id] = seen[series_id]
        return numbers

    async def get_contact_deliveries(self, edition_id: int) -> list[ContactDelivery]:
        result = await self._session.execute(
            select(
                MailCampaignORM.series_id,
                MailDeliveryORM.contact_key,
                MailDeliveryORM.attendee_id,
                MailDeliveryORM.status,
            )
            .join(MailCampaignORM, MailCampaignORM.id == MailDeliveryORM.campaign_id)
            .where(MailCampaignORM.edition_id == edition_id)
        )
        return [
            ContactDelivery(series_id, contact_key, attendee_id, DeliveryStatus(status))
            for series_id, contact_key, attendee_id, status in result.all()
        ]

    async def open_unsubscribe_link(self, token: str) -> Delivery | None:
        with every_organization(self._session):
            organization_id = await self._session.scalar(
                select(MailDeliveryORM.organization_id).where(MailDeliveryORM.unsubscribe_token == token)
            )
        if organization_id is None:
            return None
        enter_organization(self._session, organization_id)
        query = (
            select(MailDeliveryORM)
            .options(defer(MailDeliveryORM.html), defer(MailDeliveryORM.text))
            .where(MailDeliveryORM.unsubscribe_token == token)
        )
        orm = (await self._session.execute(query)).scalar_one_or_none()
        return delivery_from_orm(orm, with_content=False) if orm else None


# ── Mappers ───────────────────────────────────────────────
def _filter_to_dict(recipient_filter: RecipientFilter) -> dict:
    return {
        "team_ids": sorted(recipient_filter.team_ids),
        "include_no_team": recipient_filter.include_no_team,
        "staff": recipient_filter.staff.value,
        "option_titles": sorted(recipient_filter.option_titles),
        "audience": recipient_filter.audience.value,
        "groups": sorted(recipient_filter.groups),
        "not_received_series": sorted(recipient_filter.not_received_series),
        "contact_keys": sorted(recipient_filter.contact_keys),
        "states": sorted(recipient_filter.states),
    }


def _filter_from_dict(edition_id: int, data: dict) -> RecipientFilter:
    return RecipientFilter(
        edition_id=edition_id,
        team_ids=frozenset(data.get("team_ids", [])),
        include_no_team=bool(data.get("include_no_team", False)),
        staff=StaffFilter(data.get("staff", StaffFilter.ALL.value)),
        option_titles=frozenset(data.get("option_titles", [])),
        # Filters stored before invite lists meant ticket holders.
        audience=AudienceKind(data.get("audience", AudienceKind.TICKET_HOLDERS.value)),
        groups=frozenset(data.get("groups", [])),
        not_received_series=frozenset(data.get("not_received_series", [])),
        contact_keys=frozenset(data.get("contact_keys", [])),
        states=frozenset(data.get("states", [])),
    )


def _to_campaign(orm: MailCampaignORM) -> Campaign:
    return Campaign(
        id=orm.id,
        edition_id=orm.edition_id,
        template_id=orm.template_id,
        template_name=orm.template_name,
        subject_source=orm.subject_source,
        body_source=orm.body_source,
        recipient_filter=_filter_from_dict(orm.edition_id, orm.recipient_filter),
        created_by_email=orm.created_by_email,
        client_request_id=orm.client_request_id,
        status=CampaignStatus(orm.status),
        created_at=orm.created_at,
        series_id=orm.series_id,
    )


def delivery_from_orm(orm: MailDeliveryORM, with_content: bool) -> Delivery:
    return Delivery(
        id=orm.id,
        campaign_id=orm.campaign_id,
        contact_key=orm.contact_key,
        attendee_id=orm.attendee_id,
        invitee_id=orm.invitee_id,
        unsubscribe_token=orm.unsubscribe_token,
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
