from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.finance.domain.models.proof_state import ProofState
from app.finance.domain.models.reference import ExpenseType, IncomeType
from app.finance.domain.repositories.reference_repository import (
    ExpenseTypeRepository,
    IncomeTypeRepository,
    ProofStateRepository,
)
from app.finance.infrastructure.persistence.sqlalchemy_finance_orm import (
    ExpenseTypeORM,
    IncomeTypeORM,
    ProofStateORM,
)


class SqlAlchemyExpenseTypeRepository(ExpenseTypeRepository):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def get_all_expense_types(self) -> list[ExpenseType]:
        result = await self._session.execute(select(ExpenseTypeORM).order_by(ExpenseTypeORM.name))
        return [self._to_domain(row) for row in result.scalars()]

    async def find_expense_type_by_id(self, type_id: int) -> ExpenseType | None:
        row = await self._session.get(ExpenseTypeORM, type_id)
        return self._to_domain(row) if row else None

    async def find_expense_type_by_name(self, name: str) -> ExpenseType | None:
        result = await self._session.execute(select(ExpenseTypeORM).where(ExpenseTypeORM.name == name))
        row = result.scalar_one_or_none()
        return self._to_domain(row) if row else None

    async def save_expense_type(self, expense_type: ExpenseType) -> ExpenseType:
        orm = await self._session.get(ExpenseTypeORM, expense_type.id) if expense_type.id else None
        if orm is None:
            orm = ExpenseTypeORM()
            self._session.add(orm)
        orm.name = expense_type.name
        orm.emoji = expense_type.emoji
        await self._session.flush()
        return self._to_domain(orm)

    # ── Mappers ───────────────────────────────────────────
    @staticmethod
    def _to_domain(orm: ExpenseTypeORM) -> ExpenseType:
        return ExpenseType(id=orm.id, name=orm.name, emoji=orm.emoji)


class SqlAlchemyIncomeTypeRepository(IncomeTypeRepository):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def get_all_income_types(self) -> list[IncomeType]:
        result = await self._session.execute(select(IncomeTypeORM).order_by(IncomeTypeORM.name))
        return [self._to_domain(row) for row in result.scalars()]

    async def find_income_type_by_id(self, type_id: int) -> IncomeType | None:
        row = await self._session.get(IncomeTypeORM, type_id)
        return self._to_domain(row) if row else None

    async def find_income_type_by_name(self, name: str) -> IncomeType | None:
        result = await self._session.execute(select(IncomeTypeORM).where(IncomeTypeORM.name == name))
        row = result.scalar_one_or_none()
        return self._to_domain(row) if row else None

    async def save_income_type(self, income_type: IncomeType) -> IncomeType:
        orm = await self._session.get(IncomeTypeORM, income_type.id) if income_type.id else None
        if orm is None:
            orm = IncomeTypeORM()
            self._session.add(orm)
        orm.name = income_type.name
        orm.emoji = income_type.emoji
        await self._session.flush()
        return self._to_domain(orm)

    # ── Mappers ───────────────────────────────────────────
    @staticmethod
    def _to_domain(orm: IncomeTypeORM) -> IncomeType:
        return IncomeType(id=orm.id, name=orm.name, emoji=orm.emoji)


class SqlAlchemyProofStateRepository(ProofStateRepository):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def get_all_states(self) -> list[ProofState]:
        result = await self._session.execute(select(ProofStateORM).order_by(ProofStateORM.id))
        return [self._to_domain(row) for row in result.scalars()]

    async def find_state_by_id(self, state_id: int) -> ProofState | None:
        row = await self._session.get(ProofStateORM, state_id)
        return self._to_domain(row) if row else None

    async def find_state_by_name(self, name: str) -> ProofState | None:
        result = await self._session.execute(select(ProofStateORM).where(ProofStateORM.name == name))
        row = result.scalar_one_or_none()
        return self._to_domain(row) if row else None

    async def save_state(self, state: ProofState) -> ProofState:
        if state.is_default:
            await self._session.execute(update(ProofStateORM).values(is_default=False))
        orm = await self._session.get(ProofStateORM, state.id) if state.id else None
        if orm is None:
            orm = ProofStateORM()
            self._session.add(orm)
        for attribute in (
            "name",
            "description",
            "icon",
            "color",
            "allow_manual_assignation",
            "require_comment",
            "valid_for_budget",
            "valid_for_report",
            "mark_as_paid",
            "is_default",
            "editable_by_owner",
        ):
            setattr(orm, attribute, getattr(state, attribute))
        await self._session.flush()
        return self._to_domain(orm)

    # ── Mappers ───────────────────────────────────────────
    @staticmethod
    def _to_domain(orm: ProofStateORM) -> ProofState:
        return ProofState(
            id=orm.id,
            name=orm.name,
            description=orm.description,
            icon=orm.icon,
            color=orm.color,
            allow_manual_assignation=orm.allow_manual_assignation,
            require_comment=orm.require_comment,
            valid_for_budget=orm.valid_for_budget,
            valid_for_report=orm.valid_for_report,
            mark_as_paid=orm.mark_as_paid,
            is_default=orm.is_default,
            editable_by_owner=orm.editable_by_owner,
        )
