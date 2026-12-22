import datetime

from pydantic import BaseModel

from app.shared.application.money import Money


class SeasonResponse(BaseModel):
    label: str
    start_date: datetime.date
    end_date: datetime.date


class OccurrenceBalanceResponse(BaseModel):
    occurrence_id: int
    event_id: int
    label: str
    date: datetime.date
    earned: Money
    spent: Money
    balance: Money


class DepartmentBalanceResponse(BaseModel):
    department_id: int
    name: str
    icon: str
    allocated: Money
    earned: Money
    spent: Money
    balance: Money
    allocated_balance: Money


class OccurrenceBudgetResponse(BaseModel):
    occurrence_id: int
    allocated: Money
    # All income; general_earned is the part attached to no department (ticket sales...).
    earned: Money
    general_earned: Money
    spent: Money
    balance: Money
    departments: list[DepartmentBalanceResponse]


class BudgetItemResponse(BaseModel):
    date: datetime.date
    member_label: str
    description: str
    amount: Money
    is_deleted: bool
    expense_proof_id: int | None
    income_proof_id: int | None
