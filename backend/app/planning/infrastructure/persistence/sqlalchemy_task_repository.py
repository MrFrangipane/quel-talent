import uuid

from sqlalchemy import ColumnElement, delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.planning.domain.models.task import Task
from app.planning.domain.repositories.task_repository import TaskRepository
from app.planning.infrastructure.persistence.sqlalchemy_planning_orm import TaskORM


class SqlAlchemyTaskRepository(TaskRepository):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def get_all_tasks(self, edition_id: int) -> list[Task]:
        return await self._load(TaskORM.edition_id == edition_id)

    async def get_tasks_of(self, user_id: uuid.UUID) -> list[Task]:
        return await self._load(TaskORM.assignee_user_id == user_id)

    async def find_task_by_id(self, task_id: int) -> Task | None:
        tasks = await self._load(TaskORM.id == task_id)
        return tasks[0] if tasks else None

    async def save_task(self, task: Task) -> Task:
        orm = await self._session.get(TaskORM, task.id) if task.id else None
        if orm is None:
            orm = TaskORM(edition_id=task.edition_id)
            self._session.add(orm)
        orm.department_id = task.department_id
        orm.assignee_user_id = task.assignee_user_id
        orm.title = task.title
        orm.due = task.due
        orm.note = task.note
        orm.done_at = task.done_at
        orm.done_by_user_id = task.done_by_user_id
        await self._session.flush()
        return self._to_domain(orm)

    async def delete_task(self, task_id: int) -> None:
        await self._session.execute(delete(TaskORM).where(TaskORM.id == task_id))

    async def _load(self, condition: ColumnElement[bool]) -> list[Task]:
        rows = await self._session.execute(select(TaskORM).where(condition))
        return [self._to_domain(row) for row in rows.scalars()]

    # ── Mappers ───────────────────────────────────────────
    @staticmethod
    def _to_domain(orm: TaskORM) -> Task:
        return Task(
            id=orm.id,
            edition_id=orm.edition_id,
            department_id=orm.department_id,
            assignee_user_id=orm.assignee_user_id,
            title=orm.title,
            due=orm.due,
            note=orm.note,
            done_at=orm.done_at,
            done_by_user_id=orm.done_by_user_id,
        )
