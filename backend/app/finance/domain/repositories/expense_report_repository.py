import uuid
from abc import ABC, abstractmethod

from app.finance.domain.models.expense_report import ExpenseReport


class ExpenseReportRepository(ABC):
    @abstractmethod
    async def find_all_expense_reports(
        self, occurrence_id: int | None = None, user_id: uuid.UUID | None = None
    ) -> list[ExpenseReport]:
        """Reports matching the filters, most recent first."""

    @abstractmethod
    async def find_expense_report_by_id(self, report_id: int) -> ExpenseReport | None:
        """Return a report by id."""

    @abstractmethod
    async def save_expense_report(self, report: ExpenseReport) -> ExpenseReport:
        """Insert or update."""
