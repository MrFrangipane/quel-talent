from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.shared.domain.money import ZERO


@dataclass(frozen=True)
class Season:
    """An association season runs from September 1st to August 31st."""

    start_year: int

    @property
    def label(self) -> str:
        return f"{self.start_year}-{self.start_year + 1}"

    @property
    def start_date(self) -> date:
        return date(self.start_year, 9, 1)

    @property
    def end_date(self) -> date:
        return date(self.start_year + 1, 8, 31)


@dataclass(frozen=True)
class OccurrenceBalance:
    occurrence_id: int
    event_id: int
    event_name: str
    occurrence_name: str
    date: date
    earned: Decimal
    spent: Decimal

    @property
    def balance(self) -> Decimal:
        return self.earned - self.spent


@dataclass(frozen=True)
class DepartmentBalance:
    department_id: int
    name: str
    icon: str
    allocated: Decimal
    earned: Decimal
    spent: Decimal

    @property
    def balance(self) -> Decimal:
        return self.earned - self.spent

    @property
    def allocated_balance(self) -> Decimal:
        """What is left of the allocation, counting the department's own income as extra budget."""
        return self.allocated - self.spent + self.earned


@dataclass(frozen=True)
class OccurrenceBudget:
    occurrence_id: int
    departments: list[DepartmentBalance]
    general_earned: Decimal = ZERO
    """Income attached to no department (ticket sales...): in the result, in no budget."""

    @property
    def allocated(self) -> Decimal:
        return sum((d.allocated for d in self.departments), ZERO)

    @property
    def earned(self) -> Decimal:
        """All income of the occurrence, general and per department."""
        return self.general_earned + sum((d.earned for d in self.departments), ZERO)

    @property
    def spent(self) -> Decimal:
        return sum((d.spent for d in self.departments), ZERO)

    @property
    def balance(self) -> Decimal:
        return self.earned - self.spent


@dataclass(frozen=True)
class BudgetItem:
    """One line of a department's ledger: incomes positive, expenses negative."""

    date: date
    member_label: str
    description: str
    amount: Decimal
    is_deleted: bool
    expense_proof_id: int | None = None
    income_proof_id: int | None = None
