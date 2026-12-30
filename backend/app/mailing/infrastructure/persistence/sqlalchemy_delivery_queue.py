from collections.abc import AsyncIterator, Collection
from contextlib import asynccontextmanager
from datetime import timedelta
from typing import Any

from sqlalchemy import and_, case, exists, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.mailing.domain.models.campaign import CampaignStatus, DeliveryStatus
from app.mailing.domain.repositories.delivery_queue import ClaimedDelivery, DeliveryQueue
from app.mailing.infrastructure.persistence.sqlalchemy_campaign_repository import delivery_from_orm
from app.mailing.infrastructure.persistence.sqlalchemy_mailing_orm import MailCampaignORM, MailDeliveryORM
from app.organizations.infrastructure.persistence.sqlalchemy_organization_orm import OrganizationORM
from app.shared.domain.clock import utc_now
from app.shared.persistence.organization_scope import every_organization

_CANDIDATES = 5  # queued emails tried per claim, in case other processes take the first ones
_OPEN_CAMPAIGN = MailCampaignORM.status.in_([CampaignStatus.QUEUED.value, CampaignStatus.SENDING.value])
_IN_PROGRESS = MailDeliveryORM.status.in_([DeliveryStatus.QUEUED.value, DeliveryStatus.SENDING.value])


class SqlAlchemyDeliveryQueue(DeliveryQueue):
    """Opens its own session per call (the background sender has no request). Claims are conditional
    updates: of two processes updating the same queued row, only one changes it."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]):
        self._session_factory = session_factory

    @asynccontextmanager
    async def _transaction(self) -> AsyncIterator[AsyncSession]:
        async with self._session_factory() as session, session.begin():
            with every_organization(session):
                yield session

    async def release_stale_claims(self, older_than: timedelta, max_attempts: int) -> int:
        stale = and_(
            MailDeliveryORM.status == DeliveryStatus.SENDING.value,
            MailDeliveryORM.claimed_at < utc_now() - older_than,
        )
        async with self._transaction() as session:
            failed = await session.execute(
                update(MailDeliveryORM)
                .where(stale, MailDeliveryORM.attempts >= max_attempts)
                .values(status=DeliveryStatus.FAILED.value, error="Envoi interrompu", claimed_at=None)
            )
            requeued = await session.execute(
                update(MailDeliveryORM)
                .where(stale)
                .values(status=DeliveryStatus.QUEUED.value, claimed_at=None)
            )
        return failed.rowcount + requeued.rowcount

    async def claim_next(
        self, last_organization_id: int = 0, paused: Collection[int] = ()
    ) -> ClaimedDelivery | None:
        async with self._transaction() as session:
            candidates = await session.execute(
                select(MailDeliveryORM.id, MailDeliveryORM.campaign_id)
                .join(MailCampaignORM, MailCampaignORM.id == MailDeliveryORM.campaign_id)
                .join(OrganizationORM, OrganizationORM.id == MailDeliveryORM.organization_id)
                .where(
                    MailDeliveryORM.status == DeliveryStatus.QUEUED.value,
                    _OPEN_CAMPAIGN,
                    OrganizationORM.is_active.is_(True),
                    MailDeliveryORM.organization_id.not_in(paused),
                )
                .order_by(
                    case((MailDeliveryORM.organization_id > last_organization_id, 0), else_=1),
                    MailDeliveryORM.organization_id,
                    MailDeliveryORM.id,
                )
                .limit(_CANDIDATES)
            )
            for delivery_id, campaign_id in candidates.all():
                claimed = await session.execute(
                    update(MailDeliveryORM)
                    .where(
                        MailDeliveryORM.id == delivery_id,
                        MailDeliveryORM.status == DeliveryStatus.QUEUED.value,
                    )
                    .values(
                        status=DeliveryStatus.SENDING.value,
                        claimed_at=utc_now(),
                        attempts=MailDeliveryORM.attempts + 1,
                    )
                )
                if claimed.rowcount != 1:
                    continue  # another process took it
                await session.execute(
                    update(MailCampaignORM)
                    .where(
                        MailCampaignORM.id == campaign_id,
                        MailCampaignORM.status == CampaignStatus.QUEUED.value,
                    )
                    .values(status=CampaignStatus.SENDING.value)
                )
                orm = await session.get(MailDeliveryORM, delivery_id, populate_existing=True)
                return ClaimedDelivery(orm.organization_id, delivery_from_orm(orm, with_content=True))
        return None

    async def mark_sent(self, delivery_id: int) -> None:
        async with self._transaction() as session:
            await session.execute(
                update(MailDeliveryORM)
                .where(MailDeliveryORM.id == delivery_id)
                .values(status=DeliveryStatus.SENT.value, sent_at=utc_now(), error=None, claimed_at=None)
            )

    async def mark_failed(self, delivery_id: int, error: str, retry: bool) -> None:
        async with self._transaction() as session:
            await self._leave(session, delivery_id, error, retry)

    async def put_back(self, delivery_id: int, error: str) -> None:
        async with self._transaction() as session:
            await self._leave(session, delivery_id, error, retry=True, attempts=MailDeliveryORM.attempts - 1)

    @staticmethod
    async def _leave(session: AsyncSession, delivery_id: int, error: str, retry: bool, **values: Any) -> None:
        if retry:
            cancelled = (
                await session.scalar(
                    select(MailCampaignORM.status)
                    .join(MailDeliveryORM, MailDeliveryORM.campaign_id == MailCampaignORM.id)
                    .where(MailDeliveryORM.id == delivery_id)
                )
                == CampaignStatus.CANCELLED.value
            )
            retry = not cancelled
        status = DeliveryStatus.QUEUED if retry else DeliveryStatus.FAILED
        await session.execute(
            update(MailDeliveryORM)
            .where(MailDeliveryORM.id == delivery_id)
            .values(status=status.value, error=error[:2000], claimed_at=None, **values)
        )

    async def complete_finished_campaigns(self) -> int:
        nothing_left = ~exists().where(MailDeliveryORM.campaign_id == MailCampaignORM.id, _IN_PROGRESS)
        async with self._transaction() as session:
            result = await session.execute(
                update(MailCampaignORM)
                .where(_OPEN_CAMPAIGN, nothing_left)
                .values(status=CampaignStatus.DONE.value)
                .execution_options(synchronize_session=False)
            )
        return result.rowcount
