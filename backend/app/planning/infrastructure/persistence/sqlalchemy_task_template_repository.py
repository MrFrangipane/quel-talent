from sqlalchemy import ColumnElement, delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.planning.domain.models.task_template import TaskTemplate, TaskTemplateLine
from app.planning.domain.repositories.task_template_repository import TaskTemplateRepository
from app.planning.infrastructure.persistence.sqlalchemy_planning_orm import (
    TaskTemplateLineORM,
    TaskTemplateORM,
)


class SqlAlchemyTaskTemplateRepository(TaskTemplateRepository):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def get_all_templates(self) -> list[TaskTemplate]:
        return await self._load()

    async def find_template_by_id(self, template_id: int) -> TaskTemplate | None:
        templates = await self._load(TaskTemplateORM.id == template_id)
        return templates[0] if templates else None

    async def save_template(self, template: TaskTemplate) -> TaskTemplate:
        orm = await self._session.get(TaskTemplateORM, template.id) if template.id else None
        if orm is None:
            orm = TaskTemplateORM()
            self._session.add(orm)
        orm.name = template.name
        await self._session.flush()
        template.id = orm.id
        await self._delete_lines(orm.id)
        self._session.add_all(
            TaskTemplateLineORM(
                template_id=orm.id,
                position=position,
                title=line.title,
                department_id=line.department_id,
                days_before=line.days_before,
                note=line.note,
            )
            for position, line in enumerate(template.lines)
        )
        await self._session.flush()
        return template

    async def delete_template(self, template_id: int) -> None:
        await self._delete_lines(template_id)
        await self._session.execute(delete(TaskTemplateORM).where(TaskTemplateORM.id == template_id))

    async def _delete_lines(self, template_id: int) -> None:
        await self._session.execute(
            delete(TaskTemplateLineORM).where(TaskTemplateLineORM.template_id == template_id)
        )

    async def _load(self, *conditions: ColumnElement[bool]) -> list[TaskTemplate]:
        rows = await self._session.execute(
            select(TaskTemplateORM, TaskTemplateLineORM)
            .outerjoin(TaskTemplateLineORM, TaskTemplateLineORM.template_id == TaskTemplateORM.id)
            .where(*conditions)
            .order_by(func.lower(TaskTemplateORM.name), TaskTemplateORM.id, TaskTemplateLineORM.position)
        )
        templates: dict[int, TaskTemplate] = {}
        for orm, line in rows:
            template = templates.setdefault(orm.id, TaskTemplate(id=orm.id, name=orm.name))
            if line:
                template.lines.append(
                    TaskTemplateLine(
                        title=line.title,
                        department_id=line.department_id,
                        days_before=line.days_before,
                        note=line.note,
                    )
                )
        return list(templates.values())
