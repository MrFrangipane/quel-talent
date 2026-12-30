from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.mailing.domain.models.mail_style import MailFont, MailStyle
from app.mailing.domain.repositories.style_repository import MailStyleRepository
from app.mailing.infrastructure.persistence.sqlalchemy_mailing_orm import MailStyleORM
from app.organizations.infrastructure.persistence.sqlalchemy_organization_orm import OrganizationORM
from app.shared.persistence.organization_scope import current_organization_id


class SqlAlchemyMailStyleRepository(MailStyleRepository):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def get_style(self) -> MailStyle:
        row = await self._session.get(MailStyleORM, current_organization_id(self._session))
        if row is None:
            color = await self._session.scalar(
                select(OrganizationORM.color).where(
                    OrganizationORM.id == current_organization_id(self._session)
                )
            )
            return MailStyle(color=color) if color else MailStyle()
        return MailStyle(
            font=MailFont(row.font),
            text_size=row.text_size,
            color=row.color,
            background_color=row.background_color,
            text_color=row.text_color,
        )

    async def save_style(self, style: MailStyle) -> None:
        await self._session.merge(
            MailStyleORM(
                organization_id=current_organization_id(self._session),
                font=style.font.value,
                text_size=style.text_size,
                color=style.color,
                background_color=style.background_color,
                text_color=style.text_color,
            )
        )
        await self._session.flush()
