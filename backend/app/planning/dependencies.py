from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.departments.dependencies import get_department_budget_repo, get_department_repo
from app.departments.domain.repositories.department_repository import (
    DepartmentBudgetRepository,
    DepartmentRepository,
)
from app.events.dependencies import get_occurrence_repo
from app.events.domain.repositories.event_repository import OccurrenceRepository
from app.identity.dependencies import get_user_repo
from app.identity.domain.repositories.user_repository import UserRepository
from app.planning.domain.repositories.mission_template_repository import MissionTemplateRepository
from app.planning.domain.repositories.planning_repository import MissionRepository, VolunteerRepository
from app.planning.domain.repositories.task_repository import TaskRepository
from app.planning.domain.repositories.task_template_repository import TaskTemplateRepository
from app.planning.domain.services.planning_directory import PlanningDirectory
from app.planning.infrastructure.gateways.app_planning_directory import AppPlanningDirectory
from app.planning.infrastructure.persistence.sqlalchemy_mission_template_repository import (
    SqlAlchemyMissionTemplateRepository,
)
from app.planning.infrastructure.persistence.sqlalchemy_planning_repository import (
    SqlAlchemyMissionRepository,
    SqlAlchemyVolunteerRepository,
)
from app.planning.infrastructure.persistence.sqlalchemy_task_repository import SqlAlchemyTaskRepository
from app.planning.infrastructure.persistence.sqlalchemy_task_template_repository import (
    SqlAlchemyTaskTemplateRepository,
)
from app.shared.dependencies import get_db_session


async def get_volunteer_repo(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> VolunteerRepository:
    return SqlAlchemyVolunteerRepository(session)


async def get_mission_repo(session: Annotated[AsyncSession, Depends(get_db_session)]) -> MissionRepository:
    return SqlAlchemyMissionRepository(session)


async def get_task_repo(session: Annotated[AsyncSession, Depends(get_db_session)]) -> TaskRepository:
    return SqlAlchemyTaskRepository(session)


async def get_task_template_repo(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> TaskTemplateRepository:
    return SqlAlchemyTaskTemplateRepository(session)


async def get_mission_template_repo(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> MissionTemplateRepository:
    return SqlAlchemyMissionTemplateRepository(session)


async def get_planning_directory(
    occurrence_repo: Annotated[OccurrenceRepository, Depends(get_occurrence_repo)],
    department_repo: Annotated[DepartmentRepository, Depends(get_department_repo)],
    budget_repo: Annotated[DepartmentBudgetRepository, Depends(get_department_budget_repo)],
    user_repo: Annotated[UserRepository, Depends(get_user_repo)],
) -> PlanningDirectory:
    return AppPlanningDirectory(occurrence_repo, department_repo, budget_repo, user_repo)
