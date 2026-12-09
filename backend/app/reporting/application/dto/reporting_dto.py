import datetime

from pydantic import BaseModel


class SeasonResponse(BaseModel):
    label: str
    start_date: datetime.date
    end_date: datetime.date


class OccurrenceBalanceResponse(BaseModel):
    occurrence_id: int
    event_id: int
    label: str
    date: datetime.date
    earned: float
    spent: float
    balance: float


class DepartmentBalanceResponse(BaseModel):
    department_id: int
    name: str
    icon: str
    allocated: float
    earned: float
    spent: float
    balance: float
    allocated_balance: float


class OccurrenceBudgetResponse(BaseModel):
    occurrence_id: int
    allocated: float
    # All income; general_earned is the part attached to no department (ticket sales...).
    earned: float
    general_earned: float
    spent: float
    balance: float
    departments: list[DepartmentBalanceResponse]


class BudgetItemResponse(BaseModel):
    date: datetime.date
    member_label: str
    description: str
    amount: float
    is_deleted: bool
    expense_proof_id: int | None
    income_proof_id: int | None
