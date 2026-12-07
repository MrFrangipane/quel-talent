import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.finance.domain.models.expense_report import ExpenseReport
from app.finance.domain.repositories.expense_report_repository import ExpenseReportRepository
from app.finance.infrastructure.persistence.sqlalchemy_finance_orm import ExpenseReportORM


class SqlAlchemyExpenseReportRepository(ExpenseReportRepository):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def find_all_expense_reports(
        self, occurrence_id: int | None = None, user_id: uuid.UUID | None = None
    ) -> list[ExpenseReport]:
        query = select(ExpenseReportORM)
        if occurrence_id is not None:
            query = query.where(ExpenseReportORM.occurrence_id == occurrence_id)
        if user_id is not None:
            query = query.where(ExpenseReportORM.user_id == user_id)
        result = await self._session.execute(query.order_by(ExpenseReportORM.id.desc()))
        return [self._to_domain(row) for row in result.scalars()]

    async def find_expense_report_by_id(self, report_id: int) -> ExpenseReport | None:
        row = await self._session.get(ExpenseReportORM, report_id)
        return self._to_domain(row) if row else None

    async def save_expense_report(self, report: ExpenseReport) -> ExpenseReport:
        orm = await self._session.get(ExpenseReportORM, report.id) if report.id else None
        if orm is None:
            orm = ExpenseReportORM()
            self._session.add(orm)
        orm.user_id = report.user_id
        orm.occurrence_id = report.occurrence_id
        orm.created_at = report.created_at
        orm.total_amount = report.total_amount
        orm.pdf_filename = report.pdf_filename
        await self._session.flush()
        return self._to_domain(orm)

    # ── Mappers ───────────────────────────────────────────
    @staticmethod
    def _to_domain(orm: ExpenseReportORM) -> ExpenseReport:
        return ExpenseReport(
            id=orm.id,
            user_id=orm.user_id,
            occurrence_id=orm.occurrence_id,
            created_at=orm.created_at,
            total_amount=orm.total_amount,
            pdf_filename=orm.pdf_filename,
        )
