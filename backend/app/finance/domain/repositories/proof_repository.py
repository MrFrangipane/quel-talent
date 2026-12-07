import uuid
from abc import ABC, abstractmethod

from app.finance.domain.models.proof import ExpenseProof, IncomeProof


class ExpenseProofRepository(ABC):
    @abstractmethod
    async def find_all_expense_proofs(
        self,
        occurrence_id: int | None = None,
        user_id: uuid.UUID | None = None,
        include_internal: bool = True,
    ) -> list[ExpenseProof]:
        """Proofs matching the filters (None = no filter), most recent date first."""

    @abstractmethod
    async def find_expense_proof_by_id(self, proof_id: int) -> ExpenseProof | None:
        """Return a proof by id."""

    @abstractmethod
    async def save_expense_proof(self, proof: ExpenseProof) -> ExpenseProof:
        """Insert or update."""


class IncomeProofRepository(ABC):
    @abstractmethod
    async def find_all_income_proofs(self, occurrence_id: int | None = None) -> list[IncomeProof]:
        """Income proofs (of one occurrence), most recent date first."""

    @abstractmethod
    async def find_income_proof_by_id(self, proof_id: int) -> IncomeProof | None:
        """Return an income proof by id."""

    @abstractmethod
    async def save_income_proof(self, proof: IncomeProof) -> IncomeProof:
        """Insert or update."""
