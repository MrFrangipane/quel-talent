from sqlalchemy import ColumnElement, delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.planning.domain.models.planning import Volunteer
from app.planning.domain.models.task import Task
from app.planning.domain.repositories.task_repository import TaskRepository
from app.planning.infrastructure.persistence.sqlalchemy_planning_orm import TaskORM, VolunteerORM
from app.planning.infrastructure.persistence.sqlalchemy_planning_repository import to_volunteer


class SqlAlchemyTaskRepository(TaskRepository):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def get_all_tasks(self, occurrence_id: int) -> list[Task]:
        return await self._load(TaskORM.occurrence_id == occurrence_id)

    async def get_tasks_of(self, volunteer_id: int) -> list[Task]:
        return await self._load(TaskORM.volunteer_id == volunteer_id)

    async def find_task_by_id(self, task_id: int) -> Task | None:
        tasks = await self._load(TaskORM.id == task_id)
        return tasks[0] if tasks else None

    async def save_task(self, task: Task) -> Task:
        orm = await self._session.get(TaskORM, task.id) if task.id else None
        if orm is None:
            orm = TaskORM(occurrence_id=task.occurrence_id)
            self._session.add(orm)
        orm.department_id = task.department_id
        orm.volunteer_id = task.assignee.id if task.assignee else None
        orm.title = task.title
        orm.due = task.due
        orm.note = task.note
        orm.done_at = task.done_at
        orm.done_by_user_id = task.done_by_user_id
        await self._session.flush()
        return self._to_domain(orm, task.assignee)

    async def delete_task(self, task_id: int) -> None:
        await self._session.execute(delete(TaskORM).where(TaskORM.id == task_id))

    async def _load(self, condition: ColumnElement[bool]) -> list[Task]:
        rows = await self._session.execute(
            select(TaskORM, VolunteerORM)
            .outerjoin(VolunteerORM, VolunteerORM.id == TaskORM.volunteer_id)
            .where(condition)
        )
        return [
            self._to_domain(orm, to_volunteer(volunteer) if volunteer else None) for orm, volunteer in rows
        ]

    # ── Mappers ───────────────────────────────────────────
    @staticmethod
    def _to_domain(orm: TaskORM, assignee: Volunteer | None) -> Task:
        return Task(
            id=orm.id,
            occurrence_id=orm.occurrence_id,
            department_id=orm.department_id,
            assignee=assignee,
            title=orm.title,
            due=orm.due,
            note=orm.note,
            done_at=orm.done_at,
            done_by_user_id=orm.done_by_user_id,
        )
