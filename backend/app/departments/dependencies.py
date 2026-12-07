from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.departments.domain.repositories.department_repository import (
    DepartmentBudgetRepository,
    DepartmentRepository,
)
from app.departments.infrastructure.persistence.sqlalchemy_department_repository import (
    SqlAlchemyDepartmentBudgetRepository,
    SqlAlchemyDepartmentRepository,
)
from app.shared.dependencies import get_db_session


async def get_department_repo(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> DepartmentRepository:
    return SqlAlchemyDepartmentRepository(session)


async def get_department_budget_repo(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> DepartmentBudgetRepository:
    return SqlAlchemyDepartmentBudgetRepository(session)
