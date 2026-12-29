import uuid

from sqlalchemy import ColumnElement, delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.planning.domain.models.planning import Assignment, Mission, Volunteer
from app.planning.domain.repositories.planning_repository import MissionRepository, VolunteerRepository
from app.planning.infrastructure.persistence.sqlalchemy_planning_orm import (
    MissionAssignmentORM,
    MissionORM,
    VolunteerORM,
)


def _to_volunteer(orm: VolunteerORM) -> Volunteer:
    return Volunteer(
        id=orm.id, name=orm.name, emoji=orm.emoji, user_id=orm.user_id, is_archived=orm.is_archived
    )


class SqlAlchemyVolunteerRepository(VolunteerRepository):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def get_all_volunteers(self) -> list[Volunteer]:
        result = await self._session.execute(
            select(VolunteerORM).order_by(func.lower(VolunteerORM.name), VolunteerORM.id)
        )
        return [_to_volunteer(row) for row in result.scalars()]

    async def find_volunteer_by_id(self, volunteer_id: int) -> Volunteer | None:
        row = await self._session.get(VolunteerORM, volunteer_id)
        return _to_volunteer(row) if row else None

    async def find_volunteer_by_user(self, user_id: uuid.UUID) -> Volunteer | None:
        result = await self._session.execute(select(VolunteerORM).where(VolunteerORM.user_id == user_id))
        row = result.scalar_one_or_none()
        return _to_volunteer(row) if row else None

    async def save_volunteer(self, volunteer: Volunteer) -> Volunteer:
        orm = await self._session.get(VolunteerORM, volunteer.id) if volunteer.id else None
        if orm is None:
            orm = VolunteerORM()
            self._session.add(orm)
        orm.name = volunteer.name
        orm.emoji = volunteer.emoji
        orm.user_id = volunteer.user_id
        orm.is_archived = volunteer.is_archived
        await self._session.flush()
        return _to_volunteer(orm)


class SqlAlchemyMissionRepository(MissionRepository):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def get_all_missions(self, occurrence_id: int) -> list[Mission]:
        return await self._load(MissionORM.occurrence_id == occurrence_id)

    async def get_missions_of(self, volunteer_id: int) -> list[Mission]:
        theirs = select(MissionAssignmentORM.mission_id).where(
            MissionAssignmentORM.volunteer_id == volunteer_id
        )
        return await self._load(MissionORM.id.in_(theirs))

    async def find_mission_by_id(self, mission_id: int) -> Mission | None:
        missions = await self._load(MissionORM.id == mission_id)
        return missions[0] if missions else None

    async def save_mission(self, mission: Mission) -> Mission:
        orm = await self._session.get(MissionORM, mission.id) if mission.id else None
        if orm is None:
            orm = MissionORM(occurrence_id=mission.occurrence_id)
            self._session.add(orm)
        orm.department_id = mission.department_id
        orm.title = mission.title
        orm.day = mission.day
        orm.start_time = mission.start
        orm.end_time = mission.end
        orm.place = mission.place
        orm.people_needed = mission.people_needed
        orm.note = mission.note
        await self._session.flush()
        return self._to_domain(orm, mission.assignments)

    async def delete_mission(self, mission_id: int) -> None:
        await self._session.execute(
            delete(MissionAssignmentORM).where(MissionAssignmentORM.mission_id == mission_id)
        )
        await self._session.execute(delete(MissionORM).where(MissionORM.id == mission_id))

    async def add_assignment(self, mission_id: int, volunteer_id: int) -> bool:
        try:
            # Savepoint: two people adding the same one at once only undoes this insert.
            async with self._session.begin_nested():
                self._session.add(
                    MissionAssignmentORM(mission_id=mission_id, volunteer_id=volunteer_id, note="")
                )
                await self._session.flush()
        except IntegrityError:
            return False
        return True

    async def set_assignment_note(self, mission_id: int, volunteer_id: int, note: str) -> None:
        await self._session.execute(
            update(MissionAssignmentORM).where(*self._is(mission_id, volunteer_id)).values(note=note)
        )

    async def remove_assignment(self, mission_id: int, volunteer_id: int) -> None:
        await self._session.execute(delete(MissionAssignmentORM).where(*self._is(mission_id, volunteer_id)))

    async def _load(self, condition: ColumnElement[bool]) -> list[Mission]:
        missions = (await self._session.execute(select(MissionORM).where(condition))).scalars().all()
        assignments: dict[int, list[Assignment]] = {}
        rows = await self._session.execute(
            select(MissionAssignmentORM.mission_id, MissionAssignmentORM.note, VolunteerORM)
            .join(VolunteerORM, VolunteerORM.id == MissionAssignmentORM.volunteer_id)
            .join(MissionORM, MissionORM.id == MissionAssignmentORM.mission_id)
            .where(condition)
            .order_by(MissionAssignmentORM.id)
        )
        for mission_id, note, volunteer in rows:
            assignments.setdefault(mission_id, []).append(
                Assignment(volunteer=_to_volunteer(volunteer), note=note)
            )
        return [self._to_domain(row, assignments.get(row.id, [])) for row in missions]

    # ── Mappers ───────────────────────────────────────────
    @staticmethod
    def _is(mission_id: int, volunteer_id: int) -> tuple[ColumnElement[bool], ColumnElement[bool]]:
        return (
            MissionAssignmentORM.mission_id == mission_id,
            MissionAssignmentORM.volunteer_id == volunteer_id,
        )

    @staticmethod
    def _to_domain(orm: MissionORM, assignments: list[Assignment]) -> Mission:
        return Mission(
            id=orm.id,
            occurrence_id=orm.occurrence_id,
            department_id=orm.department_id,
            title=orm.title,
            day=orm.day,
            start=orm.start_time,
            end=orm.end_time,
            place=orm.place,
            people_needed=orm.people_needed,
            note=orm.note,
            assignments=assignments,
        )
