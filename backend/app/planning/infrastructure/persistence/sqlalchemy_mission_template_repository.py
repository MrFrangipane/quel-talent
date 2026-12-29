from sqlalchemy import ColumnElement, delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.planning.domain.models.mission_template import MissionTemplate, MissionTemplateLine
from app.planning.domain.repositories.mission_template_repository import MissionTemplateRepository
from app.planning.infrastructure.persistence.sqlalchemy_planning_orm import (
    MissionTemplateLineORM,
    MissionTemplateORM,
)


class SqlAlchemyMissionTemplateRepository(MissionTemplateRepository):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def get_all_templates(self) -> list[MissionTemplate]:
        return await self._load()

    async def find_template_by_id(self, template_id: int) -> MissionTemplate | None:
        templates = await self._load(MissionTemplateORM.id == template_id)
        return templates[0] if templates else None

    async def save_template(self, template: MissionTemplate) -> MissionTemplate:
        orm = await self._session.get(MissionTemplateORM, template.id) if template.id else None
        if orm is None:
            orm = MissionTemplateORM()
            self._session.add(orm)
        orm.name = template.name
        await self._session.flush()
        template.id = orm.id
        await self._delete_lines(orm.id)
        self._session.add_all(
            MissionTemplateLineORM(
                template_id=orm.id,
                position=position,
                title=line.title,
                department_id=line.department_id,
                days_before=line.days_before,
                start_time=line.start,
                end_time=line.end,
                every_minutes=line.every_minutes,
                place=line.place,
                people_needed=line.people_needed,
                note=line.note,
            )
            for position, line in enumerate(template.lines)
        )
        await self._session.flush()
        return template

    async def delete_template(self, template_id: int) -> None:
        await self._delete_lines(template_id)
        await self._session.execute(delete(MissionTemplateORM).where(MissionTemplateORM.id == template_id))

    async def _delete_lines(self, template_id: int) -> None:
        await self._session.execute(
            delete(MissionTemplateLineORM).where(MissionTemplateLineORM.template_id == template_id)
        )

    async def _load(self, *conditions: ColumnElement[bool]) -> list[MissionTemplate]:
        rows = await self._session.execute(
            select(MissionTemplateORM, MissionTemplateLineORM)
            .outerjoin(MissionTemplateLineORM, MissionTemplateLineORM.template_id == MissionTemplateORM.id)
            .where(*conditions)
            .order_by(
                func.lower(MissionTemplateORM.name), MissionTemplateORM.id, MissionTemplateLineORM.position
            )
        )
        templates: dict[int, MissionTemplate] = {}
        for orm, line in rows:
            template = templates.setdefault(orm.id, MissionTemplate(id=orm.id, name=orm.name))
            if line:
                template.lines.append(
                    MissionTemplateLine(
                        title=line.title,
                        department_id=line.department_id,
                        days_before=line.days_before,
                        start=line.start_time,
                        end=line.end_time,
                        every_minutes=line.every_minutes,
                        place=line.place,
                        people_needed=line.people_needed,
                        note=line.note,
                    )
                )
        return list(templates.values())
