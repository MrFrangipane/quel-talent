from abc import ABC, abstractmethod

from app.reporting.domain.finance_report import BudgetItem, EditionBalance, EditionBudget, Season
from app.reporting.domain.report_query import PeriodQuery


class ReportingReadModel(ABC):
    @abstractmethod
    async def get_seasons(self) -> list[Season]:
        """Seasons from the earliest to the latest non-deleted edition, newest first."""

    @abstractmethod
    async def get_edition_balances(self, query: PeriodQuery) -> list[EditionBalance]:
        """Earned/spent per non-deleted edition dated within the period, newest first."""

    @abstractmethod
    async def get_edition_budget(self, edition_id: int) -> EditionBudget:
        """Allocated/earned/spent per department for an edition, plus its general income."""

    @abstractmethod
    async def get_budget_items(self, edition_id: int, department_id: int | None) -> list[BudgetItem]:
        """Ledger of a department for an edition, newest first (deleted items flagged).
        Without a department: the edition's general income."""
