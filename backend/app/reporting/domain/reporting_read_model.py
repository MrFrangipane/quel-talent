from abc import ABC, abstractmethod

from app.reporting.domain.finance_report import BudgetItem, OccurrenceBalance, OccurrenceBudget, Season
from app.reporting.domain.report_query import PeriodQuery


class ReportingReadModel(ABC):
    @abstractmethod
    async def get_seasons(self) -> list[Season]:
        """Seasons from the earliest to the latest non-deleted occurrence, newest first."""

    @abstractmethod
    async def get_occurrence_balances(self, query: PeriodQuery) -> list[OccurrenceBalance]:
        """Earned/spent per non-deleted occurrence dated within the period, newest first."""

    @abstractmethod
    async def get_occurrence_budget(self, occurrence_id: int) -> OccurrenceBudget:
        """Allocated/earned/spent per department for an occurrence, plus its general income."""

    @abstractmethod
    async def get_budget_items(self, occurrence_id: int, department_id: int | None) -> list[BudgetItem]:
        """Ledger of a department for an occurrence, newest first (deleted items flagged).
        Without a department: the occurrence's general income."""
