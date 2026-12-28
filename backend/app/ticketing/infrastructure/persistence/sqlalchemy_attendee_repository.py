from sqlalchemy import Text, cast, delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.ticketing.domain.models.attendee import AttendeeAssignment, Team
from app.ticketing.domain.repositories.attendee_repository import AttendeeAssignmentRepository, TeamRepository
from app.ticketing.infrastructure.persistence.sqlalchemy_attendee_orm import AttendeeAssignmentORM, TeamORM


class SqlAlchemyAttendeeAssignmentRepository(AttendeeAssignmentRepository):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def get_all_assignments(self, occurrence_id: int) -> list[AttendeeAssignment]:
        result = await self._session.execute(
            select(AttendeeAssignmentORM).where(AttendeeAssignmentORM.occurrence_id == occurrence_id)
        )
        return [self._to_domain(row) for row in result.scalars()]

    async def save_assignment(self, assignment: AttendeeAssignment) -> AttendeeAssignment:
        result = await self._session.execute(
            select(AttendeeAssignmentORM).where(
                AttendeeAssignmentORM.attendee_id == assignment.attendee_id,
                AttendeeAssignmentORM.occurrence_id == assignment.occurrence_id,
            )
        )
        orm = result.scalar_one_or_none()
        if orm is None:
            orm = AttendeeAssignmentORM(
                attendee_id=assignment.attendee_id, occurrence_id=assignment.occurrence_id
            )
            self._session.add(orm)
        orm.is_staff = assignment.is_staff
        orm.team_id = assignment.team_id
        await self._session.flush()
        return self._to_domain(orm)

    async def unassign_team(self, team_id: int) -> None:
        await self._session.execute(
            update(AttendeeAssignmentORM).where(AttendeeAssignmentORM.team_id == team_id).values(team_id=None)
        )
        await self._session.flush()

    async def delete_assignments(self, occurrence_id: int) -> int:
        result = await self._session.execute(
            delete(AttendeeAssignmentORM).where(AttendeeAssignmentORM.occurrence_id == occurrence_id)
        )
        await self._session.flush()
        return result.rowcount or 0

    # ── Mappers ───────────────────────────────────────────
    @staticmethod
    def _to_domain(orm: AttendeeAssignmentORM) -> AttendeeAssignment:
        return AttendeeAssignment(
            id=orm.id,
            attendee_id=orm.attendee_id,
            occurrence_id=orm.occurrence_id,
            is_staff=orm.is_staff,
            team_id=orm.team_id,
        )


class SqlAlchemyTeamRepository(TeamRepository):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def get_all_teams(self, occurrence_id: int) -> list[Team]:
        result = await self._session.execute(
            select(TeamORM).where(TeamORM.occurrence_id == occurrence_id).order_by(TeamORM.name)
        )
        return [self._to_domain(row) for row in result.scalars()]

    async def find_team_by_id(self, team_id: int) -> Team | None:
        row = await self._session.get(TeamORM, team_id)
        return self._to_domain(row) if row else None

    async def find_team_by_name(self, occurrence_id: int, name: str) -> Team | None:
        result = await self._session.execute(
            select(TeamORM).where(TeamORM.occurrence_id == occurrence_id, TeamORM.name == name)
        )
        row = result.scalar_one_or_none()
        return self._to_domain(row) if row else None

    async def find_teams_by_image(self, url_part: str) -> list[Team]:
        query = (
            select(TeamORM)
            .where(
                TeamORM.logo_url.contains(url_part, autoescape=True)
                | TeamORM.banner_url.contains(url_part, autoescape=True)
                | cast(TeamORM.field_values, Text).contains(url_part, autoescape=True)
            )
            .order_by(TeamORM.name)
        )
        return [self._to_domain(row) for row in (await self._session.execute(query)).scalars()]

    async def save_team(self, team: Team) -> Team:
        orm = await self._session.get(TeamORM, team.id) if team.id else None
        if orm is None:
            orm = TeamORM()
            self._session.add(orm)
        orm.occurrence_id = team.occurrence_id
        orm.name = team.name
        orm.color = team.color
        orm.secondary_color = team.secondary_color
        orm.background_color = team.background_color
        orm.text_color = team.text_color
        orm.banner_url = team.banner_url
        orm.logo_url = team.logo_url
        orm.description = team.description
        orm.field_values = dict(team.field_values)
        await self._session.flush()
        return self._to_domain(orm)

    async def delete_team(self, team_id: int) -> None:
        await self._session.execute(delete(TeamORM).where(TeamORM.id == team_id))
        await self._session.flush()

    # ── Mappers ───────────────────────────────────────────
    @staticmethod
    def _to_domain(orm: TeamORM) -> Team:
        return Team(
            id=orm.id,
            occurrence_id=orm.occurrence_id,
            name=orm.name,
            color=orm.color,
            secondary_color=orm.secondary_color,
            background_color=orm.background_color,
            text_color=orm.text_color,
            banner_url=orm.banner_url,
            logo_url=orm.logo_url,
            description=orm.description,
            field_values=dict(orm.field_values),
        )
