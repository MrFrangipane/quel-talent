from abc import ABC, abstractmethod

from app.finance.domain.models.proof_state import ProofState
from app.finance.domain.models.reference import ExpenseType, IncomeType


class ExpenseTypeRepository(ABC):
    @abstractmethod
    async def get_all_expense_types(self) -> list[ExpenseType]:
        """Every expense type, ordered by name."""

    @abstractmethod
    async def find_expense_type_by_id(self, type_id: int) -> ExpenseType | None:
        """Return an expense type by id."""

    @abstractmethod
    async def find_expense_type_by_name(self, name: str) -> ExpenseType | None:
        """Return an expense type by its unique name."""

    @abstractmethod
    async def save_expense_type(self, expense_type: ExpenseType) -> ExpenseType:
        """Insert or update."""


class IncomeTypeRepository(ABC):
    @abstractmethod
    async def get_all_income_types(self) -> list[IncomeType]:
        """Every income type, ordered by name."""

    @abstractmethod
    async def find_income_type_by_id(self, type_id: int) -> IncomeType | None:
        """Return an income type by id."""

    @abstractmethod
    async def find_income_type_by_name(self, name: str) -> IncomeType | None:
        """Return an income type by its unique name."""

    @abstractmethod
    async def save_income_type(self, income_type: IncomeType) -> IncomeType:
        """Insert or update."""


class ProofStateRepository(ABC):
    @abstractmethod
    async def get_all_states(self) -> list[ProofState]:
        """Every proof state, ordered by id."""

    @abstractmethod
    async def find_state_by_id(self, state_id: int) -> ProofState | None:
        """Return a state by id."""

    @abstractmethod
    async def find_state_by_name(self, name: str) -> ProofState | None:
        """Return a state by its unique name."""

    @abstractmethod
    async def save_state(self, state: ProofState) -> ProofState:
        """Insert or update. Saving a default state clears the flag on the others."""
