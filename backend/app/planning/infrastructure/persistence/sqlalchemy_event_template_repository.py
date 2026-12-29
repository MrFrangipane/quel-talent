from sqlalchemy import ColumnElement, delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.planning.domain.models.event_template import EventTemplate, MissionTemplateLine, TaskTemplateLine
from app.planning.domain.repositories.event_template_repository import EventTemplateRepository
from app.planning.infrastructure.persistence.sqlalchemy_planning_orm import (
    EventTemplateMissionORM,
    EventTemplateORM,
    EventTemplateTaskORM,
)


class SqlAlchemyEventTemplateRepository(EventTemplateRepository):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def get_all_templates(self) -> list[EventTemplate]:
        return await self._load()

    async def find_template_by_id(self, template_id: int) -> EventTemplate | None:
        templates = await self._load(EventTemplateORM.id == template_id)
        return templates[0] if templates else None

    async def save_template(self, template: EventTemplate) -> EventTemplate:
        orm = await self._session.get(EventTemplateORM, template.id) if template.id else None
        if orm is None:
            orm = EventTemplateORM()
            self._session.add(orm)
        orm.name = template.name
        await self._session.flush()
        template.id = orm.id
        await self._delete_lines(orm.id)
        self._session.add_all(
            EventTemplateTaskORM(
                template_id=orm.id,
                position=position,
                title=line.title,
                department_id=line.department_id,
                days_before=line.days_before,
                note=line.note,
            )
            for position, line in enumerate(template.tasks)
        )
        self._session.add_all(
            EventTemplateMissionORM(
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
            for position, line in enumerate(template.missions)
        )
        await self._session.flush()
        return template

    async def delete_template(self, template_id: int) -> None:
        await self._delete_lines(template_id)
        await self._session.execute(delete(EventTemplateORM).where(EventTemplateORM.id == template_id))

    async def _delete_lines(self, template_id: int) -> None:
        for orm in (EventTemplateTaskORM, EventTemplateMissionORM):
            await self._session.execute(delete(orm).where(orm.template_id == template_id))

    async def _load(self, *conditions: ColumnElement[bool]) -> list[EventTemplate]:
        rows = await self._session.scalars(
            select(EventTemplateORM)
            .where(*conditions)
            .order_by(func.lower(EventTemplateORM.name), EventTemplateORM.id)
        )
        templates = {orm.id: EventTemplate(id=orm.id, name=orm.name) for orm in rows}
        for task in await self._lines(EventTemplateTaskORM, templates):
            templates[task.template_id].tasks.append(
                TaskTemplateLine(
                    title=task.title,
                    department_id=task.department_id,
                    days_before=task.days_before,
                    note=task.note,
                )
            )
        for mission in await self._lines(EventTemplateMissionORM, templates):
            templates[mission.template_id].missions.append(
                MissionTemplateLine(
                    title=mission.title,
                    department_id=mission.department_id,
                    days_before=mission.days_before,
                    start=mission.start_time,
                    end=mission.end_time,
                    every_minutes=mission.every_minutes,
                    place=mission.place,
                    people_needed=mission.people_needed,
                    note=mission.note,
                )
            )
        return list(templates.values())

    async def _lines[T: (EventTemplateTaskORM, EventTemplateMissionORM)](
        self, orm: type[T], templates: dict[int, EventTemplate]
    ) -> list[T]:
        lines = await self._session.scalars(
            select(orm).where(orm.template_id.in_(list(templates))).order_by(orm.position)
        )
        return list(lines)
