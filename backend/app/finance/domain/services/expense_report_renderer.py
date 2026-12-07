from abc import ABC, abstractmethod

from app.finance.domain.models.expense_report import ExpenseReportDocument


class ExpenseReportRenderer(ABC):
    @abstractmethod
    def render(self, document: ExpenseReportDocument) -> bytes:
        """Return the PDF bytes of the report."""
