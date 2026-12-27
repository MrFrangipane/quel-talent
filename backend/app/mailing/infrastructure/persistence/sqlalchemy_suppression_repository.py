from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.mailing.domain.models.suppression import MailSuppression, SuppressionReason
from app.mailing.domain.repositories.suppression_repository import MailSuppressionRepository
from app.mailing.infrastructure.persistence.sqlalchemy_mailing_orm import MailSuppressionORM

_CHUNK = 500  # stay under the bound-parameter limit of SQLite


class SqlAlchemyMailSuppressionRepository(MailSuppressionRepository):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def find_suppressed(self, emails: set[str]) -> set[str]:
        wanted = sorted(emails)
        found: set[str] = set()
        for start in range(0, len(wanted), _CHUNK):
            result = await self._session.execute(
                select(MailSuppressionORM.email).where(
                    MailSuppressionORM.email.in_(wanted[start : start + _CHUNK])
                )
            )
            found.update(result.scalars())
        return found

    async def get_suppressions(self) -> list[MailSuppression]:
        result = await self._session.execute(
            select(MailSuppressionORM).order_by(
                MailSuppressionORM.created_at.desc(), MailSuppressionORM.id.desc()
            )
        )
        return [
            MailSuppression(orm.email, SuppressionReason(orm.reason), orm.created_at)
            for orm in result.scalars()
        ]

    async def add_suppression(self, suppression: MailSuppression) -> bool:
        if await self.find_suppressed({suppression.email}):
            return False
        try:
            # Savepoint: the same link clicked twice at once only undoes this insert.
            async with self._session.begin_nested():
                self._session.add(
                    MailSuppressionORM(email=suppression.email, reason=suppression.reason.value)
                )
                await self._session.flush()
        except IntegrityError:
            return False
        return True

    async def remove_suppression(self, email: str) -> bool:
        result = await self._session.execute(
            delete(MailSuppressionORM).where(MailSuppressionORM.email == email)
        )
        return bool(result.rowcount)
