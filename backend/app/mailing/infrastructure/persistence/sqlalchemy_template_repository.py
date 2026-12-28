from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.content.domain.models.content import ContentScope
from app.mailing.domain.models.mail_template import MailTemplate
from app.mailing.domain.repositories.template_repository import MailTemplateRepository
from app.mailing.infrastructure.persistence.sqlalchemy_mailing_orm import MailTemplateORM


class SqlAlchemyMailTemplateRepository(MailTemplateRepository):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def get_all_templates(self) -> list[MailTemplate]:
        result = await self._session.execute(select(MailTemplateORM).order_by(MailTemplateORM.name))
        return [self._to_domain(row) for row in result.scalars()]

    async def find_template_by_id(self, template_id: int) -> MailTemplate | None:
        row = await self._session.get(MailTemplateORM, template_id)
        return self._to_domain(row) if row else None

    async def find_template_by_name(self, name: str) -> MailTemplate | None:
        query = select(MailTemplateORM).where(MailTemplateORM.name == name)
        row = (await self._session.execute(query)).scalar_one_or_none()
        return self._to_domain(row) if row else None

    async def find_template_by_preview_scope(self, scope: ContentScope) -> MailTemplate | None:
        query = select(MailTemplateORM).where(MailTemplateORM.preview_scope == scope.value).limit(1)
        row = (await self._session.execute(query)).scalar_one_or_none()
        return self._to_domain(row) if row else None

    async def save_template(self, template: MailTemplate) -> MailTemplate:
        orm = await self._session.get(MailTemplateORM, template.id) if template.id else None
        if orm is None:
            orm = MailTemplateORM()
            self._session.add(orm)
        orm.name = template.name
        orm.subject = template.subject
        orm.body_mjml = template.body_mjml
        orm.preview_scope = template.preview_scope.value if template.preview_scope else None
        orm.updated_by_email = template.updated_by_email
        await self._session.flush()
        if template.preview_scope is not None:
            await self._session.execute(
                update(MailTemplateORM)
                .where(
                    MailTemplateORM.preview_scope == template.preview_scope.value,
                    MailTemplateORM.id != orm.id,
                )
                .values(preview_scope=None, updated_at=MailTemplateORM.updated_at)
            )
        await self._session.refresh(orm)  # server-side updated_at
        return self._to_domain(orm)

    async def delete_template(self, template_id: int) -> bool:
        orm = await self._session.get(MailTemplateORM, template_id)
        if orm is None:
            return False
        await self._session.delete(orm)
        await self._session.flush()
        return True

    @staticmethod
    def _to_domain(orm: MailTemplateORM) -> MailTemplate:
        return MailTemplate(
            id=orm.id,
            name=orm.name,
            subject=orm.subject,
            body_mjml=orm.body_mjml,
            preview_scope=ContentScope(orm.preview_scope) if orm.preview_scope else None,
            updated_by_email=orm.updated_by_email,
            updated_at=orm.updated_at,
        )
