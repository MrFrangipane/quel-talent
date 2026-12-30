from sqlalchemy import and_, func, literal, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.departments.infrastructure.persistence.sqlalchemy_department_orm import (
    DepartmentBudgetORM,
    DepartmentORM,
)
from app.events.infrastructure.persistence.sqlalchemy_event_orm import EditionORM, EventORM
from app.finance.infrastructure.persistence.sqlalchemy_finance_orm import (
    ExpenseProofORM,
    IncomeProofORM,
    ProofStateORM,
)
from app.identity.infrastructure.persistence.sqlalchemy_user_orm import UserORM
from app.reporting.domain.finance_report import (
    BudgetItem,
    DepartmentBalance,
    EditionBalance,
    EditionBudget,
    Season,
)
from app.reporting.domain.report_query import PeriodQuery
from app.reporting.domain.reporting_read_model import ReportingReadModel
from app.reporting.infrastructure.persistence.sql_functions import season_start_year
from app.shared.domain.money import ZERO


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
        # Step 1: first and last season holding a non-deleted edition
        season = season_start_year(EditionORM.date)
        bounds = (
            await self._session.execute(
                select(func.min(season), func.max(season)).where(EditionORM.is_deleted.is_(False))
            )
        ).one()
        if bounds[0] is None:
            return []
        # Step 2: every season in between, newest first
        return [Season(year) for year in range(int(bounds[1]), int(bounds[0]) - 1, -1)]

    async def get_edition_balances(self, query: PeriodQuery) -> list[EditionBalance]:
        # Step 1: totals per edition, aggregated separately to avoid double counting
        spent = _spent_by(ExpenseProofORM.edition_id).subquery()
        earned = _earned_by(IncomeProofORM.edition_id).subquery()
        # Step 2: editions of the period joined to their totals
        rows = await self._session.execute(
            select(
                EditionORM.id,
                EditionORM.event_id,
                EventORM.name,
                EditionORM.name,
                EditionORM.date,
                func.coalesce(earned.c.earned, 0),
                func.coalesce(spent.c.spent, 0),
            )
            .join(EventORM, EventORM.id == EditionORM.event_id)
            .outerjoin(spent, spent.c.edition_id == EditionORM.id)
            .outerjoin(earned, earned.c.edition_id == EditionORM.id)
            .where(
                EditionORM.is_deleted.is_(False),
                EditionORM.date >= query.start_date,
                EditionORM.date <= query.end_date,
            )
            .order_by(EditionORM.date.desc(), EditionORM.id.desc())
        )
        return [
            EditionBalance(
                edition_id=row[0],
                event_id=row[1],
                event_name=row[2],
                edition_name=row[3],
                date=row[4],
                earned=row[5],
                spent=row[6],
            )
            for row in rows
        ]

    async def get_edition_budget(self, edition_id: int) -> EditionBudget:
        # Step 1: totals per department for this edition
        spent = (
            _spent_by(ExpenseProofORM.department_id)
            .where(ExpenseProofORM.edition_id == edition_id)
            .subquery()
        )
        earned = (
            _earned_by(IncomeProofORM.department_id).where(IncomeProofORM.edition_id == edition_id).subquery()
        )
        # Income attached to no department (ticket sales...): part of the result, of no budget
        general_earned = await self._session.scalar(
            select(func.sum(IncomeProofORM.amount)).where(
                IncomeProofORM.is_deleted.is_(False),
                IncomeProofORM.edition_id == edition_id,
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
                    DepartmentBudgetORM.edition_id == edition_id,
                ),
            )
            .outerjoin(spent, spent.c.department_id == DepartmentORM.id)
            .outerjoin(earned, earned.c.department_id == DepartmentORM.id)
            .order_by(DepartmentORM.name)
        )
        return EditionBudget(
            edition_id=edition_id,
            general_earned=general_earned or ZERO,
            departments=[
                DepartmentBalance(
                    department_id=row[0],
                    name=row[1],
                    icon=row[2],
                    allocated=row[3],
                    earned=row[4],
                    spent=row[5],
                )
                for row in rows
            ],
        )

    async def get_budget_items(self, edition_id: int, department_id: int | None) -> list[BudgetItem]:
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
                IncomeProofORM.edition_id == edition_id,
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
                    ExpenseProofORM.edition_id == edition_id,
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
