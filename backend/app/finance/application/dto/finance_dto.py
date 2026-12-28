import datetime
import uuid

from pydantic import BaseModel, Field

from app.finance.domain.models.expense_report import ExpenseReport
from app.finance.domain.models.proof import ExpenseProof, IncomeProof
from app.finance.domain.models.proof_state import ProofState
from app.finance.domain.models.reference import ExpenseType, IncomeType
from app.shared.application.money import Money, PositiveMoney

Severity = str


# ── Inbound ───────────────────────────────────────────────
class TypeRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    icon: str = Field(min_length=1, max_length=64)


class ProofStateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str = ""
    icon: str = Field(default="pi pi-circle", max_length=64)
    color: str = Field(default="secondary", pattern="^(success|info|warn|danger|secondary|contrast)$")
    allow_manual_assignation: bool = True
    require_comment: bool = False
    valid_for_budget: bool = True
    valid_for_report: bool = False
    mark_as_paid: bool = False
    is_default: bool = False
    editable_by_owner: bool = False


class ProofSubmission(BaseModel):
    """Form fields of a proof upload (the file travels next to them in the multipart body)."""

    event_id: int
    occurrence_id: int
    # Required for expenses; optional for incomes (none: general income).
    department_id: int | None
    type_id: int
    amount: PositiveMoney
    date: datetime.date
    description: str = Field(min_length=1, max_length=2000)
    is_internal: bool = False


class UpdateExpenseProofRequest(BaseModel):
    event_id: int
    occurrence_id: int
    department_id: int
    expense_type_id: int
    amount: PositiveMoney
    date: datetime.date
    description: str = Field(min_length=1, max_length=2000)
    is_internal: bool = False


class ReviewExpenseProofRequest(BaseModel):
    state_id: int
    comment: str = Field(default="", max_length=2000)


class UpdateIncomeProofRequest(BaseModel):
    event_id: int
    occurrence_id: int
    department_id: int | None = None
    income_type_id: int
    amount: PositiveMoney
    date: datetime.date
    description: str = Field(min_length=1, max_length=2000)


class GenerateExpenseReportRequest(BaseModel):
    user_id: uuid.UUID
    occurrence_id: int


# ── Outbound ──────────────────────────────────────────────
class TypeResponse(BaseModel):
    id: int
    name: str
    icon: str


class ProofStateResponse(BaseModel):
    id: int
    name: str
    description: str
    icon: str
    color: Severity
    allow_manual_assignation: bool
    require_comment: bool
    valid_for_budget: bool
    valid_for_report: bool
    mark_as_paid: bool
    is_default: bool
    editable_by_owner: bool


class ExpenseProofResponse(BaseModel):
    id: int
    user_id: uuid.UUID
    event_id: int
    occurrence_id: int
    department_id: int
    expense_type_id: int
    amount: Money
    date: datetime.date
    description: str
    comment: str
    reviewed_by_user_id: uuid.UUID | None  # None: not reviewed, or before reviewers were recorded
    reviewed_at: datetime.datetime | None
    is_internal: bool
    is_deleted: bool
    is_locked: bool
    report_id: int | None
    state: ProofStateResponse
    filename: str
    page_count: int


class IncomeProofResponse(BaseModel):
    id: int
    user_id: uuid.UUID
    event_id: int
    occurrence_id: int
    department_id: int | None
    income_type_id: int
    amount: Money
    date: datetime.date
    description: str
    is_deleted: bool
    filename: str
    page_count: int


class ExpenseReportResponse(BaseModel):
    id: int
    user_id: uuid.UUID
    occurrence_id: int
    created_at: datetime.datetime
    total_amount: Money


class GeneratedExpenseReportResponse(BaseModel):
    report: ExpenseReportResponse
    report_number: int
    amount: Money
    suggested_money_transfer_label: str
    target_emails: list[str]
    email_sent: bool  # False: the report is saved, its email must be sent again


class ExpenseReportEmailResponse(BaseModel):
    target_emails: list[str]


# ── Mappers ───────────────────────────────────────────────
def to_type_response(item: ExpenseType | IncomeType) -> TypeResponse:
    return TypeResponse(id=item.id, name=item.name, icon=item.icon)


def to_state_response(state: ProofState) -> ProofStateResponse:
    return ProofStateResponse(
        id=state.id,
        name=state.name,
        description=state.description,
        icon=state.icon,
        color=state.color,
        allow_manual_assignation=state.allow_manual_assignation,
        require_comment=state.require_comment,
        valid_for_budget=state.valid_for_budget,
        valid_for_report=state.valid_for_report,
        mark_as_paid=state.mark_as_paid,
        is_default=state.is_default,
        editable_by_owner=state.editable_by_owner,
    )


def to_expense_proof_response(proof: ExpenseProof, state: ProofState) -> ExpenseProofResponse:
    return ExpenseProofResponse(
        id=proof.id,
        user_id=proof.user_id,
        event_id=proof.event_id,
        occurrence_id=proof.occurrence_id,
        department_id=proof.department_id,
        expense_type_id=proof.expense_type_id,
        amount=proof.amount,
        date=proof.date,
        description=proof.description,
        comment=proof.comment,
        reviewed_by_user_id=proof.reviewed_by_user_id,
        reviewed_at=proof.reviewed_at,
        is_internal=proof.is_internal,
        is_deleted=proof.is_deleted,
        is_locked=proof.is_locked,
        report_id=proof.report_id,
        state=to_state_response(state),
        filename=proof.file.filename,
        page_count=proof.file.page_count,
    )


def to_income_proof_response(proof: IncomeProof) -> IncomeProofResponse:
    return IncomeProofResponse(
        id=proof.id,
        user_id=proof.user_id,
        event_id=proof.event_id,
        occurrence_id=proof.occurrence_id,
        department_id=proof.department_id,
        income_type_id=proof.income_type_id,
        amount=proof.amount,
        date=proof.date,
        description=proof.description,
        is_deleted=proof.is_deleted,
        filename=proof.file.filename,
        page_count=proof.file.page_count,
    )


def to_report_response(report: ExpenseReport) -> ExpenseReportResponse:
    return ExpenseReportResponse(
        id=report.id,
        user_id=report.user_id,
        occurrence_id=report.occurrence_id,
        created_at=report.created_at,
        total_amount=report.total_amount,
    )
