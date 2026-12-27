from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.events.dependencies import get_event_repo, get_occurrence_repo
from app.events.domain.repositories.event_repository import EventRepository, OccurrenceRepository
from app.shared.dependencies import get_db_session
from app.ticketing.domain.repositories.attendee_repository import AttendeeAssignmentRepository, TeamRepository
from app.ticketing.domain.repositories.invitee_repository import InviteeRepository
from app.ticketing.domain.services.occurrence_directory import OccurrenceDirectory
from app.ticketing.infrastructure.gateways.events_occurrence_directory import EventsOccurrenceDirectory
from app.ticketing.infrastructure.persistence.sqlalchemy_attendee_repository import (
    SqlAlchemyAttendeeAssignmentRepository,
    SqlAlchemyTeamRepository,
)
from app.ticketing.infrastructure.persistence.sqlalchemy_invitee_repository import SqlAlchemyInviteeRepository


async def get_attendee_assignment_repo(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> AttendeeAssignmentRepository:
    return SqlAlchemyAttendeeAssignmentRepository(session)


async def get_team_repo(session: Annotated[AsyncSession, Depends(get_db_session)]) -> TeamRepository:
    return SqlAlchemyTeamRepository(session)


async def get_occurrence_directory(
    event_repo: Annotated[EventRepository, Depends(get_event_repo)],
    occurrence_repo: Annotated[OccurrenceRepository, Depends(get_occurrence_repo)],
) -> OccurrenceDirectory:
    return EventsOccurrenceDirectory(event_repo, occurrence_repo)


async def get_invitee_repo(session: Annotated[AsyncSession, Depends(get_db_session)]) -> InviteeRepository:
    return SqlAlchemyInviteeRepository(session)
