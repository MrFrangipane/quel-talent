from collections.abc import Iterable
from dataclasses import dataclass

from app.shared.domain.errors import BusinessRuleViolation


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

    @property
    def is_reimbursable(self) -> bool:
        """Proofs in this state are waiting for an expense report."""
        return self.valid_for_report and not self.mark_as_paid

    def check_default_kept(self, is_default: bool) -> None:
        """New proofs always need a default state: it is replaced by another one, never removed."""
        if self.is_default and not is_default:
            raise BusinessRuleViolation("Choisissez un autre état par défaut plutôt que de retirer celui-ci")


class ProofStates:
    """Every configured state, and the role some of them play."""

    def __init__(self, states: Iterable[ProofState]):
        self._by_id = {state.id: state for state in states}

    def find(self, state_id: int) -> ProofState | None:
        return self._by_id.get(state_id)

    def __getitem__(self, state_id: int) -> ProofState:
        return self._by_id[state_id]

    @property
    def default(self) -> ProofState | None:
        return next((state for state in self._by_id.values() if state.is_default), None)

    @property
    def initial(self) -> ProofState:
        """The state of a new proof: the default one, else the first."""
        state = self.default or next(iter(self._by_id.values()), None)
        if state is None:
            raise BusinessRuleViolation("Aucun état de justificatif n'est configuré")
        return state

    @property
    def paid(self) -> ProofState:
        """The state of a reimbursed proof."""
        state = next((state for state in self._by_id.values() if state.mark_as_paid), None)
        if state is None:
            raise BusinessRuleViolation("Aucun état « payé » n'est configuré")
        return state
