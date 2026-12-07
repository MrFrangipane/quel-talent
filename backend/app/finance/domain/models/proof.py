import uuid
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class StoredFile:
    """An uploaded proof file, converted into one JPEG image (+ thumbnail) per page."""

    folder: str
    filename: str
    page_count: int


@dataclass
class ExpenseProof:
    """A receipt submitted by a member to be reimbursed (or recorded as internal spending)."""

    user_id: uuid.UUID
    event_id: int
    occurrence_id: int
    department_id: int
    expense_type_id: int
    amount: float
    date: date
    description: str
    file: StoredFile
    state_id: int
    is_internal: bool = False
    comment: str = ""
    report_id: int | None = None
    is_deleted: bool = False
    id: int | None = None

    @property
    def is_locked(self) -> bool:
        """Proofs included in an expense report can no longer be edited."""
        return self.report_id is not None


@dataclass
class IncomeProof:
    """Money earned by a department (sales, rentals...) recorded by an accountant."""

    user_id: uuid.UUID
    event_id: int
    occurrence_id: int
    department_id: int
    income_type_id: int
    amount: float
    date: date
    description: str
    file: StoredFile
    is_deleted: bool = False
    id: int | None = None
