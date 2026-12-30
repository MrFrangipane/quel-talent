import uuid
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from app.finance.domain.models.actor import Actor
from app.finance.domain.models.proof_state import ProofState, ProofStates
from app.shared.domain.clock import utc_now
from app.shared.domain.errors import BusinessRuleViolation, PermissionDenied, ResourceLocked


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
    edition_id: int
    department_id: int
    expense_type_id: int
    amount: Decimal
    date: date
    description: str
    file: StoredFile
    state_id: int
    is_internal: bool = False
    comment: str = ""
    # Who gave the current state, and when; None while it waits for a review (or if reviewed before
    # reviewers were recorded).
    reviewed_by_user_id: uuid.UUID | None = None
    reviewed_at: datetime | None = None
    report_id: int | None = None
    is_deleted: bool = False
    id: int | None = None

    @property
    def is_locked(self) -> bool:
        """Proofs included in an expense report can no longer be edited."""
        return self.report_id is not None

    def check_unlocked(self) -> None:
        if self.is_locked:
            raise ResourceLocked(
                "Ce justificatif fait partie d'une note de frais et ne peut plus être modifié"
            )

    def check_editable_by(self, actor: Actor, states: ProofStates) -> None:
        """Owners (managers too, for their own) edit or delete their proofs in the states that allow it;
        managers any proof of someone else. Nobody edits a proof included in a report."""
        if not actor.can_edit(self.user_id):
            raise PermissionDenied("Vous ne pouvez modifier que vos propres dépenses")
        self.check_unlocked()
        if actor.owns(self.user_id) and not states[self.state_id].editable_by_owner:
            raise ResourceLocked(
                "Ce justificatif a déjà été traité : demandez à un trésorier de le repasser en attente "
                "pour le modifier"
            )

    def edit(
        self,
        actor: Actor,
        states: ProofStates,
        *,
        event_id: int,
        edition_id: int,
        department_id: int,
        expense_type_id: int,
        amount: Decimal,
        date: date,
        description: str,
        is_internal: bool,
    ) -> None:
        """Change the details. A proof fixed by its owner (e.g. once rejected) is to be reviewed again:
        it goes back to the default state."""
        self.check_editable_by(actor, states)
        self.event_id = event_id
        self.edition_id = edition_id
        self.department_id = department_id
        self.expense_type_id = expense_type_id
        self.amount = amount
        self.date = date
        self.description = description.strip()
        self.is_internal = is_internal
        if actor.owns(self.user_id) and states.default is not None:
            self.state_id = states.default.id
            self.reviewed_by_user_id = None
            self.reviewed_at = None

    def review(self, actor: Actor, state_id: int, comment: str, states: ProofStates) -> None:
        """Give the state chosen by an accountant, with a comment when that state requires one. Someone
        else than the owner must do it."""
        if actor.owns(self.user_id):
            raise PermissionDenied(
                "Vous ne pouvez pas traiter vos propres dépenses : demandez à un autre trésorier"
            )
        self.check_unlocked()
        state = states.find(state_id)
        if state is None or not state.allow_manual_assignation:
            raise BusinessRuleViolation("Cet état ne peut pas être attribué manuellement")
        if state.require_comment and not comment.strip():
            raise BusinessRuleViolation(f"Un commentaire est requis pour l'état « {state.name} »")
        self.state_id = state.id
        self.comment = comment.strip()
        self.reviewed_by_user_id = actor.user_id
        self.reviewed_at = utc_now()

    def set_deleted(self, deleted: bool, actor: Actor, states: ProofStates) -> None:
        """Soft delete or restore, under the same conditions as editing."""
        self.check_editable_by(actor, states)
        self.is_deleted = deleted

    def is_reimbursable(self, states: ProofStates) -> bool:
        """Validated, paid by the member, and not reimbursed yet."""
        return (
            not self.is_internal
            and not self.is_deleted
            and not self.is_locked
            and states[self.state_id].is_reimbursable
        )

    def reimburse(self, report_id: int, paid: ProofState) -> None:
        """Lock the proof into an expense report and mark it as paid."""
        self.report_id = report_id
        self.state_id = paid.id


@dataclass
class IncomeProof:
    """Money received for an edition, recorded by an accountant.

    Without a department it is general income (ticket sales, grants...): it counts in the
    edition's result but in no department's budget. With a department it is income that
    department may spend again (merch sales, bar...), so it adds to that department's budget.
    """

    user_id: uuid.UUID
    event_id: int
    edition_id: int
    department_id: int | None
    income_type_id: int
    amount: Decimal
    date: date
    description: str
    file: StoredFile
    is_deleted: bool = False
    id: int | None = None

    def set_deleted(self, deleted: bool, actor: Actor) -> None:
        """Soft delete or restore."""
        if not actor.can_edit(self.user_id):
            raise PermissionDenied("Vous ne pouvez modifier que vos propres recettes")
        self.is_deleted = deleted
