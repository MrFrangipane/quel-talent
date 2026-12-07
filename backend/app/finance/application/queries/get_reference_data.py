from app.finance.application.dto.finance_dto import (
    ProofStateResponse,
    TypeResponse,
    to_state_response,
    to_type_response,
)
from app.finance.domain.repositories.reference_repository import (
    ExpenseTypeRepository,
    IncomeTypeRepository,
    ProofStateRepository,
)


class GetExpenseTypesQuery:
    def __init__(self, repo: ExpenseTypeRepository):
        self._repo = repo

    async def execute(self) -> list[TypeResponse]:
        return [to_type_response(t) for t in await self._repo.get_all_expense_types()]


class GetIncomeTypesQuery:
    def __init__(self, repo: IncomeTypeRepository):
        self._repo = repo

    async def execute(self) -> list[TypeResponse]:
        return [to_type_response(t) for t in await self._repo.get_all_income_types()]


class GetProofStatesQuery:
    def __init__(self, repo: ProofStateRepository):
        self._repo = repo

    async def execute(self, manually_assignable_only: bool = False) -> list[ProofStateResponse]:
        states = await self._repo.get_all_states()
        if manually_assignable_only:
            states = [s for s in states if s.allow_manual_assignation]
        return [to_state_response(s) for s in states]
