from sqlalchemy import and_, func, literal, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.departments.infrastructure.persistence.sqlalchemy_department_orm import (
    DepartmentBudgetORM,
    DepartmentORM,
)
from app.events.infrastructure.persistence.sqlalchemy_event_orm import EventORM, OccurrenceORM
from app.finance.infrastructure.persistence.sqlalchemy_finance_orm import (
    ExpenseProofORM,
    IncomeProofORM,
    ProofStateORM,
)
from app.identity.infrastructure.persistence.sqlalchemy_user_orm import UserORM
from app.reporting.domain.finance_report import (
    BudgetItem,
    DepartmentBalance,
    OccurrenceBalance,
    OccurrenceBudget,
    Season,
)
from app.reporting.domain.report_query import PeriodQuery
from app.reporting.domain.reporting_read_model import ReportingReadModel
from app.reporting.infrastructure.persistence.sql_functions import season_start_year


def _member_label(name: str | None, email: str | None, *, internal: bool) -> str:
    """Budget line member: the user's display name (name + surname, else email, as in
    `User.display_name`), prefixed for lines paid with the association's money."""
    display = (name or "").strip() or (email or "")
    if not internal:
        return display
    return f"Interne ({display})" if display else "Interne"


def _spent_by(*group_columns):
    """Spent = non-deleted expense proofs whose state counts for the budget."""
    return (
        select(*group_columns, func.sum(ExpenseProofORM.amount).label("spent"))
        .join(ProofStateORM, ProofStateORM.id == ExpenseProofORM.state_id)
        .where(ExpenseProofORM.is_deleted.is_(False), ProofStateORM.valid_for_budget.is_(True))
        .group_by(*group_columns)
    )


def _earned_by(*group_columns):
    """Earned = non-deleted income proofs."""
    return (
        select(*group_columns, func.sum(IncomeProofORM.amount).label("earned"))
        .where(IncomeProofORM.is_deleted.is_(False))
        .group_by(*group_columns)
    )


class SqlAlchemyReportingReadModel(ReportingReadModel):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def get_seasons(self) -> list[Season]:
        # Step 1: first and last season holding a non-deleted occurrence
        season = season_start_year(OccurrenceORM.date)
        bounds = (
            await self._session.execute(
                select(func.min(season), func.max(season)).where(OccurrenceORM.is_deleted.is_(False))
            )
        ).one()
        if bounds[0] is None:
            return []
        # Step 2: every season in between, newest first
        return [Season(year) for year in range(int(bounds[1]), int(bounds[0]) - 1, -1)]

    async def get_occurrence_balances(self, query: PeriodQuery) -> list[OccurrenceBalance]:
        # Step 1: totals per occurrence, aggregated separately to avoid double counting
        spent = _spent_by(ExpenseProofORM.occurrence_id).subquery()
        earned = _earned_by(IncomeProofORM.occurrence_id).subquery()
        # Step 2: occurrences of the period joined to their totals
        rows = await self._session.execute(
            select(
                OccurrenceORM.id,
                OccurrenceORM.event_id,
                EventORM.name,
                OccurrenceORM.name,
                OccurrenceORM.date,
                func.coalesce(earned.c.earned, 0),
                func.coalesce(spent.c.spent, 0),
            )
            .join(EventORM, EventORM.id == OccurrenceORM.event_id)
            .outerjoin(spent, spent.c.occurrence_id == OccurrenceORM.id)
            .outerjoin(earned, earned.c.occurrence_id == OccurrenceORM.id)
            .where(
                OccurrenceORM.is_deleted.is_(False),
                OccurrenceORM.date >= query.start_date,
                OccurrenceORM.date <= query.end_date,
            )
            .order_by(OccurrenceORM.date.desc(), OccurrenceORM.id.desc())
        )
        return [
            OccurrenceBalance(
                occurrence_id=row[0],
                event_id=row[1],
                event_name=row[2],
                occurrence_name=row[3],
                date=row[4],
                earned=round(float(row[5]), 2),
                spent=round(float(row[6]), 2),
            )
            for row in rows
        ]

    async def get_occurrence_budget(self, occurrence_id: int) -> OccurrenceBudget:
        # Step 1: totals per department for this occurrence
        spent = (
            _spent_by(ExpenseProofORM.department_id)
            .where(ExpenseProofORM.occurrence_id == occurrence_id)
            .subquery()
        )
        earned = (
            _earned_by(IncomeProofORM.department_id)
            .where(IncomeProofORM.occurrence_id == occurrence_id)
            .subquery()
        )
        # Income attached to no department (ticket sales...): part of the result, of no budget
        general_earned = await self._session.scalar(
            select(func.sum(IncomeProofORM.amount)).where(
                IncomeProofORM.is_deleted.is_(False),
                IncomeProofORM.occurrence_id == occurrence_id,
                IncomeProofORM.department_id.is_(None),
            )
        )
        # Step 2: every department with its allocation (0 when none stored) and totals
        rows = await self._session.execute(
            select(
                DepartmentORM.id,
                DepartmentORM.name,
                DepartmentORM.icon,
                func.coalesce(DepartmentBudgetORM.allocated_budget, 0),
                func.coalesce(earned.c.earned, 0),
                func.coalesce(spent.c.spent, 0),
            )
            .outerjoin(
                DepartmentBudgetORM,
                and_(
                    DepartmentBudgetORM.department_id == DepartmentORM.id,
                    DepartmentBudgetORM.occurrence_id == occurrence_id,
                ),
            )
            .outerjoin(spent, spent.c.department_id == DepartmentORM.id)
            .outerjoin(earned, earned.c.department_id == DepartmentORM.id)
            .order_by(DepartmentORM.name)
        )
        return OccurrenceBudget(
            occurrence_id=occurrence_id,
            general_earned=round(float(general_earned or 0), 2),
            departments=[
                DepartmentBalance(
                    department_id=row[0],
                    name=row[1],
                    icon=row[2],
                    allocated=round(float(row[3]), 2),
                    earned=round(float(row[4]), 2),
                    spent=round(float(row[5]), 2),
                )
                for row in rows
            ],
        )

    async def get_budget_items(self, occurrence_id: int, department_id: int | None) -> list[BudgetItem]:
        member_name = func.trim(UserORM.name + literal(" ") + UserORM.surname)

        # Step 1: incomes, always shown as internal
        incomes = await self._session.execute(
            select(
                IncomeProofORM.id,
                IncomeProofORM.date,
                member_name,
                IncomeProofORM.description,
                IncomeProofORM.amount,
                IncomeProofORM.is_deleted,
                UserORM.email,
            )
            .join(UserORM, UserORM.id == IncomeProofORM.user_id)
            .where(
                IncomeProofORM.occurrence_id == occurrence_id,
                IncomeProofORM.department_id.is_(None)
                if department_id is None
                else IncomeProofORM.department_id == department_id,
            )
        )
        # Step 2: expenses whose state counts for the budget, negative. Expenses always have a
        # department, so general income (no department) has none.
        expenses = (
            []
            if department_id is None
            else await self._session.execute(
                select(
                    ExpenseProofORM.id,
                    ExpenseProofORM.date,
                    member_name,
                    ExpenseProofORM.description,
                    ExpenseProofORM.amount,
                    ExpenseProofORM.is_deleted,
                    ExpenseProofORM.is_internal,
                    UserORM.email,
                )
                .join(UserORM, UserORM.id == ExpenseProofORM.user_id)
                .join(ProofStateORM, ProofStateORM.id == ExpenseProofORM.state_id)
                .where(
                    ExpenseProofORM.occurrence_id == occurrence_id,
                    ExpenseProofORM.department_id == department_id,
                    ProofStateORM.valid_for_budget.is_(True),
                )
            )
        )
        items = [
            BudgetItem(
                date=r[1],
                member_label=_member_label(r[2], r[6], internal=True),
                description=r[3],
                amount=r[4],
                is_deleted=r[5],
                income_proof_id=r[0],
            )
            for r in incomes
        ] + [
            BudgetItem(
                date=r[1],
                member_label=_member_label(r[2], r[7], internal=r[6]),
                description=r[3],
                amount=-r[4],
                is_deleted=r[5],
                expense_proof_id=r[0],
            )
            for r in expenses
        ]
        return sorted(items, key=lambda item: item.date, reverse=True)
