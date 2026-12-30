from dataclasses import dataclass


@dataclass
class ExpenseType:
    name: str
    emoji: str
    id: int | None = None


@dataclass
class IncomeType:
    name: str
    emoji: str
    id: int | None = None
