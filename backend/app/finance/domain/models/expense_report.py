import uuid
from dataclasses import dataclass, field
from datetime import date, datetime


@dataclass
class ExpenseReport:
    """« Note de frais »: groups a member's validated proofs of one occurrence for reimbursement."""

    user_id: uuid.UUID
    occurrence_id: int
    created_at: datetime
    total_amount: float = 0.0
    pdf_filename: str = ""
    id: int | None = None


@dataclass(frozen=True)
class Member:
    id: uuid.UUID
    email: str
    name: str
    surname: str

    @property
    def display_name(self) -> str:
        return f"{self.name} {self.surname}".strip() or self.email


@dataclass(frozen=True)
class OccurrenceLabel:
    event_id: int
    event_name: str
    occurrence_name: str


@dataclass(frozen=True)
class ExpenseReportLine:
    date: date
    department_name: str
    expense_type_name: str
    description: str
    amount: float
    comment: str
    page_images: list[bytes] = field(default_factory=list)


@dataclass(frozen=True)
class ExpenseReportDocument:
    """Everything needed to render the PDF of an expense report."""

    report_number: int
    generated_at: datetime
    member_name: str
    event_name: str
    occurrence_name: str
    lines: list[ExpenseReportLine]
    logo: bytes | None = None

    @property
    def total_amount(self) -> float:
        return round(sum(line.amount for line in self.lines), 2)
