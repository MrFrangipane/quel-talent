import uuid
from pathlib import PurePath

from app.finance.application.dto.finance_dto import (
    ExpenseProofResponse,
    IncomeProofResponse,
    ProofSubmission,
    to_expense_proof_response,
    to_income_proof_response,
)
from app.finance.domain.models.proof import ExpenseProof, IncomeProof
from app.finance.domain.repositories.proof_repository import ExpenseProofRepository, IncomeProofRepository
from app.finance.domain.repositories.reference_repository import (
    ExpenseTypeRepository,
    IncomeTypeRepository,
    ProofStateRepository,
)
from app.finance.domain.services.document_storage import DocumentStorage
from app.finance.domain.services.finance_directory import FinanceDirectory
from app.shared.domain.errors import BusinessRuleViolation

ALLOWED_EXTENSIONS = (".png", ".jpg", ".jpeg", ".pdf")


def _check_upload(filename: str, content: bytes, max_size: int) -> None:
    if PurePath(filename).suffix.lower() not in ALLOWED_EXTENSIONS:
        raise BusinessRuleViolation("Type de fichier invalide (png, jpg ou pdf uniquement)")
    if not content:
        raise BusinessRuleViolation("Le fichier est vide")
    if len(content) > max_size:
        raise BusinessRuleViolation(f"Fichier trop volumineux (maximum {max_size // (1024 * 1024)} Mo)")


async def check_allocation(
    directory: FinanceDirectory, event_id: int, occurrence_id: int, department_id: int | None
) -> None:
    """Raise when the occurrence does not exist, belongs to another event, or the department is unknown.

    No department is accepted here (general income); expenses check for one themselves."""
    label = await directory.find_occurrence_label(occurrence_id)
    if label is None or label.event_id != event_id:
        raise BusinessRuleViolation("Occurrence inconnue pour cet évènement")
    if department_id is not None and department_id not in await directory.department_names():
        raise BusinessRuleViolation("Pôle inconnu")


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
        _check_upload(filename, content, self._max_upload_size)
        if form.department_id is None:
            raise BusinessRuleViolation("Pôle obligatoire pour une dépense")
        await check_allocation(self._directory, form.event_id, form.occurrence_id, form.department_id)
        if await self._type_repo.find_expense_type_by_id(form.type_id) is None:
            raise BusinessRuleViolation("Type de dépense inconnu")
        states = await self._state_repo.get_all_states()
        default_state = next((s for s in states if s.is_default), states[0] if states else None)
        if default_state is None:
            raise BusinessRuleViolation("Aucun état de justificatif n'est configuré")

        stored = await self._storage.store_proof(filename, content)
        proof = await self._repo.save_expense_proof(
            ExpenseProof(
                user_id=user_id,
                event_id=form.event_id,
                occurrence_id=form.occurrence_id,
                department_id=form.department_id,
                expense_type_id=form.type_id,
                amount=round(form.amount, 2),
                date=form.date,
                description=form.description.strip(),
                is_internal=form.is_internal,
                file=stored,
                state_id=default_state.id,
            )
        )
        return to_expense_proof_response(proof, default_state)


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
        _check_upload(filename, content, self._max_upload_size)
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
                amount=round(form.amount, 2),
                date=form.date,
                description=form.description.strip(),
                file=stored,
            )
        )
        return to_income_proof_response(proof)
