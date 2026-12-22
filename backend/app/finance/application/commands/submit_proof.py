import uuid

from app.finance.application.dto.finance_dto import (
    ExpenseProofResponse,
    IncomeProofResponse,
    ProofSubmission,
    to_expense_proof_response,
    to_income_proof_response,
)
from app.finance.domain.models.proof import ExpenseProof, IncomeProof
from app.finance.domain.models.proof_state import ProofStates
from app.finance.domain.repositories.proof_repository import ExpenseProofRepository, IncomeProofRepository
from app.finance.domain.repositories.reference_repository import (
    ExpenseTypeRepository,
    IncomeTypeRepository,
    ProofStateRepository,
)
from app.finance.domain.services.allocation_rules import check_allocation
from app.finance.domain.services.document_storage import DocumentStorage
from app.finance.domain.services.finance_directory import FinanceDirectory
from app.finance.domain.services.upload_rules import check_upload
from app.shared.domain.errors import BusinessRuleViolation


class SubmitExpenseProofCommand:
    def __init__(
        self,
        repo: ExpenseProofRepository,
        type_repo: ExpenseTypeRepository,
        state_repo: ProofStateRepository,
        storage: DocumentStorage,
        directory: FinanceDirectory,
        max_upload_size: int,
    ):
        self._repo = repo
        self._type_repo = type_repo
        self._state_repo = state_repo
        self._storage = storage
        self._directory = directory
        self._max_upload_size = max_upload_size

    async def execute(
        self, user_id: uuid.UUID, form: ProofSubmission, filename: str, content: bytes
    ) -> ExpenseProofResponse:
        check_upload(filename, content, self._max_upload_size)
        if form.department_id is None:
            raise BusinessRuleViolation("Pôle obligatoire pour une dépense")
        await check_allocation(self._directory, form.event_id, form.occurrence_id, form.department_id)
        if await self._type_repo.find_expense_type_by_id(form.type_id) is None:
            raise BusinessRuleViolation("Type de dépense inconnu")
        state = ProofStates(await self._state_repo.get_all_states()).initial

        stored = await self._storage.store_proof(filename, content)
        proof = await self._repo.save_expense_proof(
            ExpenseProof(
                user_id=user_id,
                event_id=form.event_id,
                occurrence_id=form.occurrence_id,
                department_id=form.department_id,
                expense_type_id=form.type_id,
                amount=form.amount,
                date=form.date,
                description=form.description.strip(),
                is_internal=form.is_internal,
                file=stored,
                state_id=state.id,
            )
        )
        return to_expense_proof_response(proof, state)


class SubmitIncomeProofCommand:
    def __init__(
        self,
        repo: IncomeProofRepository,
        type_repo: IncomeTypeRepository,
        storage: DocumentStorage,
        directory: FinanceDirectory,
        max_upload_size: int,
    ):
        self._repo = repo
        self._type_repo = type_repo
        self._storage = storage
        self._directory = directory
        self._max_upload_size = max_upload_size

    async def execute(
        self, user_id: uuid.UUID, form: ProofSubmission, filename: str, content: bytes
    ) -> IncomeProofResponse:
        check_upload(filename, content, self._max_upload_size)
        await check_allocation(self._directory, form.event_id, form.occurrence_id, form.department_id)
        if await self._type_repo.find_income_type_by_id(form.type_id) is None:
            raise BusinessRuleViolation("Type de recette inconnu")

        stored = await self._storage.store_proof(filename, content)
        proof = await self._repo.save_income_proof(
            IncomeProof(
                user_id=user_id,
                event_id=form.event_id,
                occurrence_id=form.occurrence_id,
                department_id=form.department_id,
                income_type_id=form.type_id,
                amount=form.amount,
                date=form.date,
                description=form.description.strip(),
                file=stored,
            )
        )
        return to_income_proof_response(proof)
