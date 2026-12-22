import uuid

from app.finance.application.dto.finance_dto import (
    ExpenseProofResponse,
    IncomeProofResponse,
    to_expense_proof_response,
    to_income_proof_response,
)
from app.finance.domain.models.actor import Actor
from app.finance.domain.models.proof import StoredFile
from app.finance.domain.repositories.proof_repository import ExpenseProofRepository, IncomeProofRepository
from app.finance.domain.repositories.reference_repository import ProofStateRepository
from app.finance.domain.services.document_storage import DocumentStorage
from app.shared.domain.errors import PermissionDenied


class GetExpenseProofsQuery:
    """Expense proofs filtered by occurrence and/or member. `include_internal=False` is the
    « Mes dépenses » view."""

    def __init__(self, repo: ExpenseProofRepository, state_repo: ProofStateRepository):
        self._repo = repo
        self._state_repo = state_repo

    async def execute(
        self, occurrence_id: int | None, user_id: uuid.UUID | None, include_internal: bool = True
    ) -> list[ExpenseProofResponse]:
        states = {s.id: s for s in await self._state_repo.get_all_states()}
        proofs = await self._repo.find_all_expense_proofs(occurrence_id, user_id, include_internal)
        return [to_expense_proof_response(p, states[p.state_id]) for p in proofs]


class GetIncomeProofsQuery:
    def __init__(self, repo: IncomeProofRepository):
        self._repo = repo

    async def execute(self, occurrence_id: int | None) -> list[IncomeProofResponse]:
        return [to_income_proof_response(p) for p in await self._repo.find_all_income_proofs(occurrence_id)]


async def _page_or_placeholder(
    storage: DocumentStorage, file: StoredFile, page: int, thumbnail: bool
) -> bytes:
    return await storage.read_proof_page(file, page, thumbnail) or await storage.missing_page_placeholder()


class GetExpenseProofPageQuery:
    """One page image (or its thumbnail) of an expense proof; the owner or a manager may see it."""

    def __init__(self, repo: ExpenseProofRepository, storage: DocumentStorage):
        self._repo = repo
        self._storage = storage

    async def execute(self, actor: Actor, proof_id: int, page: int, thumbnail: bool) -> bytes | None:
        proof = await self._repo.find_expense_proof_by_id(proof_id)
        if proof is None:
            return None
        if not actor.can_edit(proof.user_id):
            raise PermissionDenied("Justificatif d'un autre membre")
        return await _page_or_placeholder(self._storage, proof.file, page, thumbnail)


class GetIncomeProofPageQuery:
    def __init__(self, repo: IncomeProofRepository, storage: DocumentStorage):
        self._repo = repo
        self._storage = storage

    async def execute(self, proof_id: int, page: int, thumbnail: bool) -> bytes | None:
        proof = await self._repo.find_income_proof_by_id(proof_id)
        if proof is None:
            return None
        return await _page_or_placeholder(self._storage, proof.file, page, thumbnail)


class GetExpenseProofOriginalQuery:
    """The file as uploaded (filename, bytes); the owner or a manager may see it."""

    def __init__(self, repo: ExpenseProofRepository, storage: DocumentStorage):
        self._repo = repo
        self._storage = storage

    async def execute(self, actor: Actor, proof_id: int) -> tuple[str, bytes] | None:
        proof = await self._repo.find_expense_proof_by_id(proof_id)
        if proof is None:
            return None
        if not actor.can_edit(proof.user_id):
            raise PermissionDenied("Justificatif d'un autre membre")
        content = await self._storage.read_proof_original(proof.file)
        return None if content is None else (proof.file.filename, content)


class GetIncomeProofOriginalQuery:
    def __init__(self, repo: IncomeProofRepository, storage: DocumentStorage):
        self._repo = repo
        self._storage = storage

    async def execute(self, proof_id: int) -> tuple[str, bytes] | None:
        proof = await self._repo.find_income_proof_by_id(proof_id)
        if proof is None:
            return None
        content = await self._storage.read_proof_original(proof.file)
        return None if content is None else (proof.file.filename, content)
