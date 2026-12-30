import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.events.infrastructure.persistence.sqlalchemy_event_orm import EditionORM
from app.planning.domain.models.planning import Mission
from app.planning.domain.repositories.todo_repository import AssignedMission, TodoRepository
from app.planning.infrastructure.persistence.sqlalchemy_planning_orm import (
    MissionAssignmentORM,
    MissionORM,
    TaskORM,
    VolunteerORM,
)
from app.shared.persistence.association_scope import every_association


class SqlAlchemyTodoRepository(TodoRepository):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def count_open_tasks(self, user_id: uuid.UUID, association_ids: set[int]) -> dict[int, int]:
        with every_association(self._session):
            rows = await self._session.execute(
                select(TaskORM.association_id, func.count(TaskORM.id))
                .join(VolunteerORM, VolunteerORM.id == TaskORM.volunteer_id)
                .join(EditionORM, EditionORM.id == TaskORM.edition_id)
                .where(
                    VolunteerORM.user_id == user_id,
                    TaskORM.association_id.in_(association_ids),
                    TaskORM.done_at.is_(None),
                    EditionORM.is_deleted.is_(False),
                )
                .group_by(TaskORM.association_id)
            )
        return {association_id: count for association_id, count in rows}

    async def get_missions(self, user_id: uuid.UUID, association_ids: set[int]) -> list[AssignedMission]:
        with every_association(self._session):
            rows = await self._session.execute(
                select(
                    MissionORM.association_id,
                    MissionORM.edition_id,
                    MissionORM.title,
                    MissionORM.day,
                    MissionORM.start_time,
                    MissionORM.end_time,
                    EditionORM.date,
                )
                .join(MissionAssignmentORM, MissionAssignmentORM.mission_id == MissionORM.id)
                .join(VolunteerORM, VolunteerORM.id == MissionAssignmentORM.volunteer_id)
                .join(EditionORM, EditionORM.id == MissionORM.edition_id)
                .where(
                    VolunteerORM.user_id == user_id,
                    MissionORM.association_id.in_(association_ids),
                    EditionORM.is_deleted.is_(False),
                )
            )
        return [
            AssignedMission(
                association_id=association_id,
                mission=Mission(edition_id=edition_id, title=title, day=day, start=start, end=end),
                edition_date=edition_date,
            )
            for association_id, edition_id, title, day, start, end, edition_date in rows
        ]
