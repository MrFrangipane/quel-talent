from app.finance.application.dto.finance_dto import (
    ExpenseProofResponse,
    ReviewExpenseProofRequest,
    UpdateExpenseProofRequest,
    to_expense_proof_response,
)
from app.finance.domain.models.actor import Actor
from app.finance.domain.models.proof_state import ProofStates
from app.finance.domain.repositories.proof_repository import ExpenseProofRepository
from app.finance.domain.repositories.reference_repository import ExpenseTypeRepository, ProofStateRepository
from app.finance.domain.services.allocation_rules import check_allocation
from app.finance.domain.services.finance_directory import FinanceDirectory
from app.shared.domain.errors import BusinessRuleViolation, NotFound


class UpdateExpenseProofCommand:
    """Edit the details of a proof (owner or manager)."""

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
    ) -> ExpenseProofResponse:
        proof = await self._repo.find_expense_proof_by_id(proof_id)
        if proof is None:
            raise NotFound("Expense proof not found")
        states = ProofStates(await self._state_repo.get_all_states())
        proof.check_editable_by(actor, states)
        await check_allocation(self._directory, body.event_id, body.edition_id, body.department_id)
        if await self._type_repo.find_expense_type_by_id(body.expense_type_id) is None:
            raise BusinessRuleViolation("Type de dépense inconnu")

        proof.edit(actor, states, **dict(body))
        saved = await self._repo.save_expense_proof(proof)
        return to_expense_proof_response(saved, states[saved.state_id])


class ReviewExpenseProofCommand:
    """Accountant review of someone else's proof: assign a state, with a comment."""

    def __init__(self, repo: ExpenseProofRepository, state_repo: ProofStateRepository):
        self._repo = repo
        self._state_repo = state_repo

    async def execute(
        self, actor: Actor, proof_id: int, body: ReviewExpenseProofRequest
    ) -> ExpenseProofResponse:
        proof = await self._repo.find_expense_proof_by_id(proof_id)
        if proof is None:
            raise NotFound("Expense proof not found")
        states = ProofStates(await self._state_repo.get_all_states())
        proof.review(actor, body.state_id, body.comment, states)
        saved = await self._repo.save_expense_proof(proof)
        return to_expense_proof_response(saved, states[saved.state_id])


class SetExpenseProofDeletedCommand:
    """Soft delete or restore a proof (owner or manager)."""

    def __init__(self, repo: ExpenseProofRepository, state_repo: ProofStateRepository):
        self._repo = repo
        self._state_repo = state_repo

    async def execute(self, actor: Actor, proof_id: int, deleted: bool) -> ExpenseProofResponse:
        proof = await self._repo.find_expense_proof_by_id(proof_id)
        if proof is None:
            raise NotFound("Expense proof not found")
        states = ProofStates(await self._state_repo.get_all_states())
        proof.set_deleted(deleted, actor, states)
        saved = await self._repo.save_expense_proof(proof)
        return to_expense_proof_response(saved, states[saved.state_id])
