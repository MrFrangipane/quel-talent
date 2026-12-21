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


@dataclass
class ProofState:
    """Review state of an expense proof (pending, validated, paid, rejected...), configurable by admins."""

    name: str
    description: str = ""
    icon: str = "pi pi-circle"
    color: str = "secondary"  # PrimeNG severity: success, info, warn, danger, secondary, contrast
    allow_manual_assignation: bool = True  # accountants may pick it while reviewing
    require_comment: bool = False  # picking it requires an explanation (e.g. rejection)
    valid_for_budget: bool = True  # proofs in this state count as spent budget
    valid_for_report: bool = False  # proofs in this state may go into an expense report
    mark_as_paid: bool = False  # the state given to proofs once reimbursed through a report
    is_default: bool = False  # the state of newly submitted proofs
    # owners may still edit (or delete) their proofs in this state, e.g. pending or rejected; once
    # validated or paid only accountants can, so a review is never silently outdated
    editable_by_owner: bool = False
    id: int | None = None
