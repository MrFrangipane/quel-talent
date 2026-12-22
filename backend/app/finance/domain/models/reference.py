from dataclasses import dataclass


@dataclass
class ExpenseType:
    name: str
    icon: str
    id: int | None = None


@dataclass
class IncomeType:
    name: str
    icon: str
    id: int | None = None
