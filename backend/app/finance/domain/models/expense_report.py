import uuid
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal

from app.finance.domain.models.proof import ExpenseProof
from app.finance.domain.models.proof_state import ProofStates
from app.shared.domain.clock import to_french_time
from app.shared.domain.errors import BusinessRuleViolation
from app.shared.domain.money import ZERO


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
class EditionLabel:
    event_id: int
    event_name: str
    edition_name: str


@dataclass
class ExpenseReport:
    """« Note de frais »: groups a member's validated proofs of one edition for reimbursement."""

    user_id: uuid.UUID
    edition_id: int
    created_at: datetime
    total_amount: Decimal = ZERO
    pdf_filename: str = ""
    id: int | None = None

    def pdf_name(self, member: Member, label: EditionLabel) -> str:
        return (
            f"Note de Frais {self.id:04d}-{label.event_name}-{label.edition_name}-"
            f"{member.display_name}-{to_french_time(self.created_at).strftime('%Y%m%d%H%M%S')}.pdf"
        )

    def money_transfer_label(self, member: Member, label: EditionLabel) -> str:
        """What the treasurer writes on the bank transfer."""
        return f"NdF {self.id}: {label.event_name} {label.edition_name} - {member.name} {member.surname}"


def proofs_to_reimburse(proofs: Iterable[ExpenseProof], states: ProofStates) -> list[ExpenseProof]:
    """The proofs that go into a member's next report, oldest first."""
    selected = [proof for proof in proofs if proof.is_reimbursable(states)]
    if not selected:
        raise BusinessRuleViolation("Aucune dépense validée à rembourser pour ce membre et cette édition")
    return sorted(selected, key=lambda proof: (proof.date, proof.id))


def total_amount(items: Iterable["ExpenseProof | ExpenseReportLine"]) -> Decimal:
    return sum((item.amount for item in items), ZERO)


@dataclass(frozen=True)
class ExpenseReportLine:
    date: date
    department_name: str
    expense_type_name: str
    description: str
    amount: Decimal
    comment: str
    page_images: list[bytes] = field(default_factory=list)


@dataclass(frozen=True)
class Letterhead:
    """What tells whose document it is."""

    organization_name: str
    color: str = ""  # "#db2777"; empty: the default one
    logo: bytes | None = None


@dataclass(frozen=True)
class ExpenseReportDocument:
    """Everything needed to render the PDF of an expense report."""

    report_number: int
    generated_at: datetime  # in French time
    member_name: str
    event_name: str
    edition_name: str
    lines: list[ExpenseReportLine]
    letterhead: Letterhead

    @property
    def total_amount(self) -> Decimal:
        return total_amount(self.lines)
