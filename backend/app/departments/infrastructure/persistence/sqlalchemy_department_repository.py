from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.departments.domain.models.department import Department, DepartmentBudget
from app.departments.domain.repositories.department_repository import (
    DepartmentBudgetRepository,
    DepartmentRepository,
)
from app.departments.infrastructure.persistence.sqlalchemy_department_orm import (
    DepartmentBudgetORM,
    DepartmentORM,
)


class SqlAlchemyDepartmentRepository(DepartmentRepository):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def get_all_departments(self) -> list[Department]:
        result = await self._session.execute(select(DepartmentORM).order_by(DepartmentORM.name))
        return [self._to_domain(row) for row in result.scalars()]

    async def find_department_by_id(self, department_id: int) -> Department | None:
        row = await self._session.get(DepartmentORM, department_id)
        return self._to_domain(row) if row else None

    async def find_department_by_name(self, name: str) -> Department | None:
        result = await self._session.execute(select(DepartmentORM).where(DepartmentORM.name == name))
        row = result.scalar_one_or_none()
        return self._to_domain(row) if row else None

    async def save_department(self, department: Department) -> Department:
        orm = await self._session.get(DepartmentORM, department.id) if department.id else None
        if orm is None:
            orm = DepartmentORM()
            self._session.add(orm)
        orm.name = department.name
        orm.icon = department.icon
        await self._session.flush()
        return self._to_domain(orm)

    # ── Mappers ───────────────────────────────────────────
    @staticmethod
    def _to_domain(orm: DepartmentORM) -> Department:
        return Department(id=orm.id, name=orm.name, icon=orm.icon)


class SqlAlchemyDepartmentBudgetRepository(DepartmentBudgetRepository):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def get_all_budgets(self, occurrence_id: int) -> list[DepartmentBudget]:
        result = await self._session.execute(
            select(DepartmentBudgetORM).where(DepartmentBudgetORM.occurrence_id == occurrence_id)
        )
        return [self._to_domain(row) for row in result.scalars()]

    async def _find_orm(self, occurrence_id: int, department_id: int) -> DepartmentBudgetORM | None:
        result = await self._session.execute(
            select(DepartmentBudgetORM).where(
                DepartmentBudgetORM.occurrence_id == occurrence_id,
                DepartmentBudgetORM.department_id == department_id,
            )
        )
        return result.scalar_one_or_none()

    async def find_budget(self, occurrence_id: int, department_id: int) -> DepartmentBudget | None:
        row = await self._find_orm(occurrence_id, department_id)
        return self._to_domain(row) if row else None

    async def save_budget(self, budget: DepartmentBudget) -> DepartmentBudget:
        orm = await self._find_orm(budget.occurrence_id, budget.department_id)
        if orm is None:
            orm = DepartmentBudgetORM(occurrence_id=budget.occurrence_id, department_id=budget.department_id)
            self._session.add(orm)
        orm.allocated_budget = budget.allocated_budget
        orm.chief_user_id = budget.chief_user_id
        orm.deputy_chief_user_id = budget.deputy_chief_user_id
        orm.deputy_chief_2_user_id = budget.deputy_chief_2_user_id
        await self._session.flush()
        return self._to_domain(orm)

    # ── Mappers ───────────────────────────────────────────
    @staticmethod
    def _to_domain(orm: DepartmentBudgetORM) -> DepartmentBudget:
        return DepartmentBudget(
            id=orm.id,
            department_id=orm.department_id,
            occurrence_id=orm.occurrence_id,
            allocated_budget=orm.allocated_budget,
            chief_user_id=orm.chief_user_id,
            deputy_chief_user_id=orm.deputy_chief_user_id,
            deputy_chief_2_user_id=orm.deputy_chief_2_user_id,
        )
