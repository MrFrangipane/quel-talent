from app.finance.application.dto.finance_dto import (
    ProofStateRequest,
    ProofStateResponse,
    TypeRequest,
    TypeResponse,
    to_state_response,
    to_type_response,
)
from app.finance.domain.models.proof_state import ProofState
from app.finance.domain.models.reference import ExpenseType, IncomeType
from app.finance.domain.repositories.reference_repository import (
    ExpenseTypeRepository,
    IncomeTypeRepository,
    ProofStateRepository,
)
from app.shared.domain.errors import AlreadyExists, NotFound


class SaveExpenseTypeCommand:
    """Create (`type_id` None) or update an expense type."""

    def __init__(self, repo: ExpenseTypeRepository):
        self._repo = repo

    async def execute(self, type_id: int | None, body: TypeRequest) -> TypeResponse:
        expense_type = ExpenseType(name="", emoji="")
        if type_id is not None:
            expense_type = await self._repo.find_expense_type_by_id(type_id)
            if expense_type is None:
                raise NotFound("Expense type not found")
        homonym = await self._repo.find_expense_type_by_name(body.name.strip())
        if homonym and homonym.id != type_id:
            raise AlreadyExists("Un type de dépense porte déjà ce nom")
        expense_type.name = body.name.strip()
        expense_type.emoji = body.emoji
        return to_type_response(await self._repo.save_expense_type(expense_type))


class SaveIncomeTypeCommand:
    """Create (`type_id` None) or update an income type."""

    def __init__(self, repo: IncomeTypeRepository):
        self._repo = repo

    async def execute(self, type_id: int | None, body: TypeRequest) -> TypeResponse:
        income_type = IncomeType(name="", emoji="")
        if type_id is not None:
            income_type = await self._repo.find_income_type_by_id(type_id)
            if income_type is None:
                raise NotFound("Income type not found")
        homonym = await self._repo.find_income_type_by_name(body.name.strip())
        if homonym and homonym.id != type_id:
            raise AlreadyExists("Un type de recette porte déjà ce nom")
        income_type.name = body.name.strip()
        income_type.emoji = body.emoji
        return to_type_response(await self._repo.save_income_type(income_type))


class SaveProofStateCommand:
    """Create (`state_id` None) or update a proof state."""

    def __init__(self, repo: ProofStateRepository):
        self._repo = repo

    async def execute(self, state_id: int | None, body: ProofStateRequest) -> ProofStateResponse:
        state = ProofState(name="")
        if state_id is not None:
            state = await self._repo.find_state_by_id(state_id)
            if state is None:
                raise NotFound("Proof state not found")
        homonym = await self._repo.find_state_by_name(body.name.strip())
        if homonym and homonym.id != state_id:
            raise AlreadyExists("Un état porte déjà ce nom")
        state.check_default_kept(body.is_default)
        for attribute, value in body.model_dump().items():
            setattr(state, attribute, value)
        state.name = body.name.strip()
        return to_state_response(await self._repo.save_state(state))
