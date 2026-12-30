from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.departments.dependencies import get_department_budget_repo, get_department_repo
from app.departments.domain.repositories.department_repository import (
    DepartmentBudgetRepository,
    DepartmentRepository,
)
from app.events.dependencies import get_edition_repo
from app.events.domain.repositories.event_repository import EditionRepository
from app.identity.dependencies import get_user_repo
from app.identity.domain.repositories.user_repository import UserRepository
from app.planning.domain.repositories.event_template_repository import EventTemplateRepository
from app.planning.domain.repositories.planning_repository import MissionRepository, VolunteerRepository
from app.planning.domain.repositories.task_repository import TaskRepository
from app.planning.domain.repositories.todo_repository import TodoRepository
from app.planning.domain.services.planning_directory import PlanningDirectory
from app.planning.infrastructure.gateways.app_planning_directory import AppPlanningDirectory
from app.planning.infrastructure.persistence.sqlalchemy_event_template_repository import (
    SqlAlchemyEventTemplateRepository,
)
from app.planning.infrastructure.persistence.sqlalchemy_planning_repository import (
    SqlAlchemyMissionRepository,
    SqlAlchemyVolunteerRepository,
)
from app.planning.infrastructure.persistence.sqlalchemy_task_repository import SqlAlchemyTaskRepository
from app.planning.infrastructure.persistence.sqlalchemy_todo_repository import SqlAlchemyTodoRepository
from app.shared.dependencies import get_db_session


async def get_volunteer_repo(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> VolunteerRepository:
    return SqlAlchemyVolunteerRepository(session)


async def get_mission_repo(session: Annotated[AsyncSession, Depends(get_db_session)]) -> MissionRepository:
    return SqlAlchemyMissionRepository(session)


async def get_task_repo(session: Annotated[AsyncSession, Depends(get_db_session)]) -> TaskRepository:
    return SqlAlchemyTaskRepository(session)


async def get_todo_repo(session: Annotated[AsyncSession, Depends(get_db_session)]) -> TodoRepository:
    return SqlAlchemyTodoRepository(session)


async def get_event_template_repo(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> EventTemplateRepository:
    return SqlAlchemyEventTemplateRepository(session)


async def get_planning_directory(
    edition_repo: Annotated[EditionRepository, Depends(get_edition_repo)],
    department_repo: Annotated[DepartmentRepository, Depends(get_department_repo)],
    budget_repo: Annotated[DepartmentBudgetRepository, Depends(get_department_budget_repo)],
    user_repo: Annotated[UserRepository, Depends(get_user_repo)],
) -> PlanningDirectory:
    return AppPlanningDirectory(edition_repo, department_repo, budget_repo, user_repo)
