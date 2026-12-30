import uuid

from pydantic import BaseModel, Field

from app.departments.domain.models.department import Department, DepartmentBudget
from app.shared.application.emoji import Emoji
from app.shared.application.money import Money, PositiveOrZeroMoney


# ── Inbound ───────────────────────────────────────────────
class DepartmentRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    emoji: Emoji


class DepartmentBudgetRequest(BaseModel):
    allocated_budget: PositiveOrZeroMoney
    chief_user_id: uuid.UUID | None = None
    deputy_chief_user_id: uuid.UUID | None = None
    deputy_chief_2_user_id: uuid.UUID | None = None


# ── Outbound ──────────────────────────────────────────────
class DepartmentResponse(BaseModel):
    id: int
    name: str
    emoji: str


class DepartmentBudgetResponse(BaseModel):
    department_id: int
    edition_id: int
    allocated_budget: Money
    chief_user_id: uuid.UUID | None
    deputy_chief_user_id: uuid.UUID | None
    deputy_chief_2_user_id: uuid.UUID | None


def to_department_response(department: Department) -> DepartmentResponse:
    return DepartmentResponse(id=department.id, name=department.name, emoji=department.emoji)


def to_budget_response(budget: DepartmentBudget) -> DepartmentBudgetResponse:
    return DepartmentBudgetResponse(
        department_id=budget.department_id,
        edition_id=budget.edition_id,
        allocated_budget=budget.allocated_budget,
        chief_user_id=budget.chief_user_id,
        deputy_chief_user_id=budget.deputy_chief_user_id,
        deputy_chief_2_user_id=budget.deputy_chief_2_user_id,
    )
