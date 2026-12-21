from app.finance.application.actor import Actor
from app.finance.application.commands.submit_proof import check_allocation
from app.finance.application.dto.finance_dto import (
    ExpenseProofResponse,
    ReviewExpenseProofRequest,
    UpdateExpenseProofRequest,
    to_expense_proof_response,
)
from app.finance.domain.models.proof import ExpenseProof
from app.finance.domain.models.reference import ProofState
from app.finance.domain.repositories.proof_repository import ExpenseProofRepository
from app.finance.domain.repositories.reference_repository import ExpenseTypeRepository, ProofStateRepository
from app.finance.domain.services.finance_directory import FinanceDirectory
from app.shared.domain.errors import BusinessRuleViolation, PermissionDenied, ResourceLocked

OWNER_LOCKED = (
    "Ce justificatif a déjà été traité : demandez à un trésorier de le repasser en attente pour le modifier"
)


async def check_owner_may_change(
    actor: Actor, proof: ExpenseProof, state_repo: ProofStateRepository
) -> ProofState | None:
    """Owners change their proofs only in the states that allow it (managers always may).

    Returns the proof's state when the owner (not a manager) is the one changing it."""
    if actor.is_manager:
        return None
    state = await state_repo.find_state_by_id(proof.state_id)
    if state is None or not state.editable_by_owner:
        raise ResourceLocked(OWNER_LOCKED)
    return state


class UpdateExpenseProofCommand:
    """Edit the details of a proof (owner or manager). Proofs included in a report are locked, and
    owners edit only in the states that allow it. An owner fixing a proof in another state than the
    default one (e.g. rejected) sends it back to the default state, to be reviewed again."""

    def __init__(
        self,
        repo: ExpenseProofRepository,
        type_repo: ExpenseTypeRepository,
        state_repo: ProofStateRepository,
        directory: FinanceDirectory,
    ):
        self._repo = repo
        self._type_repo = type_repo
        self._state_repo = state_repo
        self._directory = directory

    async def execute(
        self, actor: Actor, proof_id: int, body: UpdateExpenseProofRequest
    ) -> ExpenseProofResponse | None:
        proof = await self._repo.find_expense_proof_by_id(proof_id)
        if proof is None:
            return None
        if not actor.can_edit(proof.user_id):
            raise PermissionDenied("Vous ne pouvez modifier que vos propres dépenses")
        if proof.is_locked:
            raise ResourceLocked(
                "Ce justificatif fait partie d'une note de frais et ne peut plus être modifié"
            )
        owner_state = await check_owner_may_change(actor, proof, self._state_repo)
        await check_allocation(self._directory, body.event_id, body.occurrence_id, body.department_id)
        if await self._type_repo.find_expense_type_by_id(body.expense_type_id) is None:
            raise BusinessRuleViolation("Type de dépense inconnu")

        proof.event_id = body.event_id
        proof.occurrence_id = body.occurrence_id
        proof.department_id = body.department_id
        proof.expense_type_id = body.expense_type_id
        proof.amount = round(body.amount, 2)
        proof.date = body.date
        proof.description = body.description.strip()
        proof.is_internal = body.is_internal
        if owner_state is not None and not owner_state.is_default:
            default_state = next((s for s in await self._state_repo.get_all_states() if s.is_default), None)
            if default_state is not None:
                proof.state_id = default_state.id
        saved = await self._repo.save_expense_proof(proof)
        return to_expense_proof_response(saved, await self._state_repo.find_state_by_id(saved.state_id))


class ReviewExpenseProofCommand:
    """Accountant review: assign a manually assignable state, with a comment when the state requires it."""

    def __init__(self, repo: ExpenseProofRepository, state_repo: ProofStateRepository):
        self._repo = repo
        self._state_repo = state_repo

    async def execute(self, proof_id: int, body: ReviewExpenseProofRequest) -> ExpenseProofResponse | None:
        proof = await self._repo.find_expense_proof_by_id(proof_id)
        if proof is None:
            return None
        if proof.is_locked:
            raise ResourceLocked(
                "Ce justificatif fait partie d'une note de frais et ne peut plus être modifié"
            )
        state = await self._state_repo.find_state_by_id(body.state_id)
        if state is None or not state.allow_manual_assignation:
            raise BusinessRuleViolation("Cet état ne peut pas être attribué manuellement")
        if state.require_comment and not body.comment.strip():
            raise BusinessRuleViolation(f"Un commentaire est requis pour l'état « {state.name} »")

        proof.state_id = state.id
        proof.comment = body.comment.strip()
        return to_expense_proof_response(await self._repo.save_expense_proof(proof), state)


class SetExpenseProofDeletedCommand:
    """Soft delete or restore a proof (owner or manager), with the same locks as editing it."""

    def __init__(self, repo: ExpenseProofRepository, state_repo: ProofStateRepository):
        self._repo = repo
        self._state_repo = state_repo

    async def execute(self, actor: Actor, proof_id: int, deleted: bool) -> ExpenseProofResponse | None:
        proof = await self._repo.find_expense_proof_by_id(proof_id)
        if proof is None:
            return None
        if not actor.can_edit(proof.user_id):
            raise PermissionDenied("Vous ne pouvez modifier que vos propres dépenses")
        if proof.is_locked:
            raise ResourceLocked(
                "Ce justificatif fait partie d'une note de frais et ne peut plus être modifié"
            )
        await check_owner_may_change(actor, proof, self._state_repo)
        proof.is_deleted = deleted
        saved = await self._repo.save_expense_proof(proof)
        return to_expense_proof_response(saved, await self._state_repo.find_state_by_id(saved.state_id))
