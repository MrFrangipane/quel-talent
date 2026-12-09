from dataclasses import dataclass
from datetime import date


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
    earned: float
    spent: float

    @property
    def balance(self) -> float:
        return round(self.earned - self.spent, 2)


@dataclass(frozen=True)
class DepartmentBalance:
    department_id: int
    name: str
    icon: str
    allocated: float
    earned: float
    spent: float

    @property
    def balance(self) -> float:
        return round(self.earned - self.spent, 2)

    @property
    def allocated_balance(self) -> float:
        """What is left of the allocation, counting the department's own income as extra budget."""
        return round(self.allocated - self.spent + self.earned, 2)


@dataclass(frozen=True)
class OccurrenceBudget:
    occurrence_id: int
    departments: list[DepartmentBalance]
    general_earned: float = 0.0
    """Income attached to no department (ticket sales...): in the result, in no budget."""

    @property
    def allocated(self) -> float:
        return round(sum(d.allocated for d in self.departments), 2)

    @property
    def earned(self) -> float:
        """All income of the occurrence, general and per department."""
        return round(self.general_earned + sum(d.earned for d in self.departments), 2)

    @property
    def spent(self) -> float:
        return round(sum(d.spent for d in self.departments), 2)

    @property
    def balance(self) -> float:
        return round(self.earned - self.spent, 2)


@dataclass(frozen=True)
class BudgetItem:
    """One line of a department's ledger: incomes positive, expenses negative."""

    date: date
    member_label: str
    description: str
    amount: float
    is_deleted: bool
    expense_proof_id: int | None = None
    income_proof_id: int | None = None
