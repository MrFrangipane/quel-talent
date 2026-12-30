from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.organizations.infrastructure.persistence.sqlalchemy_organization_orm import OrganizationORM
from app.shared.persistence.organization_scope import enter_organization, every_organization
from app.surveys.domain.models.survey import Survey, SurveyAnswer
from app.surveys.domain.repositories.survey_repository import SurveyRepository
from app.surveys.domain.services.definition_codec import definition_from_dict, definition_to_dict
from app.surveys.infrastructure.persistence.sqlalchemy_survey_orm import SurveyAnswerORM, SurveyORM


class SqlAlchemySurveyRepository(SurveyRepository):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def find_all_surveys(self, edition_id: int, include_deleted: bool) -> list[Survey]:
        query = select(SurveyORM).where(SurveyORM.edition_id == edition_id)
        if not include_deleted:
            query = query.where(SurveyORM.is_deleted.is_(False))
        result = await self._session.execute(query.order_by(SurveyORM.title))
        return [self._to_domain(row) for row in result.scalars()]

    async def _find_orm(self, slug: str) -> SurveyORM | None:
        return (
            await self._session.execute(select(SurveyORM).where(SurveyORM.slug == slug))
        ).scalar_one_or_none()

    async def find_survey_by_slug(self, slug: str, include_deleted: bool = False) -> Survey | None:
        row = await self._find_orm(slug)
        if row is None or (row.is_deleted and not include_deleted):
            return None
        return self._to_domain(row)

    async def is_slug_taken(self, slug: str) -> bool:
        with every_organization(self._session):
            return await self._session.scalar(select(SurveyORM.id).where(SurveyORM.slug == slug)) is not None

    async def open_public_survey(self, slug: str) -> Survey | None:
        with every_organization(self._session):
            organization_id = await self._session.scalar(
                select(SurveyORM.organization_id)
                .join(OrganizationORM, OrganizationORM.id == SurveyORM.organization_id)
                .where(SurveyORM.slug == slug, OrganizationORM.is_active.is_(True))
            )
        if organization_id is None:
            return None
        enter_organization(self._session, organization_id)
        return await self.find_survey_by_slug(slug)

    async def save_survey(self, survey: Survey) -> Survey:
        orm = await self._session.get(SurveyORM, survey.id) if survey.id else None
        if orm is None:
            orm = SurveyORM()
            self._session.add(orm)
        orm.slug = survey.slug
        orm.title = survey.title
        orm.definition = definition_to_dict(survey.definition)
        orm.edition_id = survey.edition_id
        orm.answers_locked = survey.answers_locked
        orm.is_deleted = survey.is_deleted
        await self._session.flush()
        return self._to_domain(orm)

    async def count_answers(self, survey_id: int) -> int:
        query = select(func.count(SurveyAnswerORM.id)).where(SurveyAnswerORM.survey_id == survey_id)
        return (await self._session.execute(query)).scalar_one()

    async def find_all_answers(self, survey_id: int) -> list[SurveyAnswer]:
        result = await self._session.execute(
            select(SurveyAnswerORM).where(SurveyAnswerORM.survey_id == survey_id).order_by(SurveyAnswerORM.id)
        )
        return [self._answer_to_domain(row) for row in result.scalars()]

    async def _find_answer_orm(self, survey_id: int, attendee_id: str) -> SurveyAnswerORM | None:
        result = await self._session.execute(
            select(SurveyAnswerORM).where(
                SurveyAnswerORM.survey_id == survey_id, SurveyAnswerORM.attendee_id == attendee_id
            )
        )
        return result.scalar_one_or_none()

    async def find_answer(self, survey_id: int, attendee_id: str) -> SurveyAnswer | None:
        row = await self._find_answer_orm(survey_id, attendee_id)
        return self._answer_to_domain(row) if row else None

    async def save_answer(self, answer: SurveyAnswer) -> SurveyAnswer:
        orm = await self._find_answer_orm(answer.survey_id, answer.attendee_id)
        if orm is None:
            orm = SurveyAnswerORM(survey_id=answer.survey_id, attendee_id=answer.attendee_id)
            self._session.add(orm)
        orm.answers = dict(answer.answers)
        await self._session.flush()
        await self._session.refresh(orm)
        return self._answer_to_domain(orm)

    # ── Mappers ───────────────────────────────────────────
    @staticmethod
    def _to_domain(orm: SurveyORM) -> Survey:
        return Survey(
            id=orm.id,
            slug=orm.slug,
            title=orm.title,
            definition=definition_from_dict(orm.definition),
            edition_id=orm.edition_id,
            answers_locked=orm.answers_locked,
            is_deleted=orm.is_deleted,
        )

    @staticmethod
    def _answer_to_domain(orm: SurveyAnswerORM) -> SurveyAnswer:
        return SurveyAnswer(
            id=orm.id,
            survey_id=orm.survey_id,
            attendee_id=orm.attendee_id,
            answers=dict(orm.answers or {}),
            created_at=orm.created_at,
            updated_at=orm.updated_at,
        )
