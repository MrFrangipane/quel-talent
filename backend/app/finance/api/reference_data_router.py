from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.finance.application.commands.save_reference_data import (
    SaveExpenseTypeCommand,
    SaveIncomeTypeCommand,
    SaveProofStateCommand,
)
from app.finance.application.dto.finance_dto import (
    ProofStateRequest,
    ProofStateResponse,
    TypeRequest,
    TypeResponse,
)
from app.finance.application.queries.get_reference_data import (
    GetExpenseTypesQuery,
    GetIncomeTypesQuery,
    GetProofStatesQuery,
)
from app.finance.dependencies import get_expense_type_repo, get_income_type_repo, get_proof_state_repo
from app.finance.domain.repositories.reference_repository import (
    ExpenseTypeRepository,
    IncomeTypeRepository,
    ProofStateRepository,
)
from app.identity.dependencies import require_permission
from app.identity.domain.models.permission import Permission
from app.identity.domain.models.user import User

expense_types_router = APIRouter()
income_types_router = APIRouter()
proof_states_router = APIRouter()


def _found(result, what: str):
    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{what} not found")
    return result


# ── Expense types ─────────────────────────────────────────
@expense_types_router.get(
    "/expense-types", response_model=list[TypeResponse], operation_id="get_expense_types"
)
async def get_expense_types(
    _: Annotated[User, Depends(require_permission(Permission.READ_EVENTS))],
    repo: Annotated[ExpenseTypeRepository, Depends(get_expense_type_repo)],
):
    return await GetExpenseTypesQuery(repo).execute()


@expense_types_router.post(
    "/expense-types",
    response_model=TypeResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="create_expense_type",
)
async def create_expense_type(
    body: TypeRequest,
    _: Annotated[User, Depends(require_permission(Permission.MANAGE_CONFIGURATION))],
    repo: Annotated[ExpenseTypeRepository, Depends(get_expense_type_repo)],
):
    return await SaveExpenseTypeCommand(repo).execute(None, body)


@expense_types_router.put(
    "/expense-types/{type_id}", response_model=TypeResponse, operation_id="update_expense_type"
)
async def update_expense_type(
    type_id: int,
    body: TypeRequest,
    _: Annotated[User, Depends(require_permission(Permission.MANAGE_CONFIGURATION))],
    repo: Annotated[ExpenseTypeRepository, Depends(get_expense_type_repo)],
):
    return _found(await SaveExpenseTypeCommand(repo).execute(type_id, body), "Expense type")


# ── Income types ──────────────────────────────────────────
@income_types_router.get("/income-types", response_model=list[TypeResponse], operation_id="get_income_types")
async def get_income_types(
    _: Annotated[User, Depends(require_permission(Permission.READ_EVENTS))],
    repo: Annotated[IncomeTypeRepository, Depends(get_income_type_repo)],
):
    return await GetIncomeTypesQuery(repo).execute()


@income_types_router.post(
    "/income-types",
    response_model=TypeResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="create_income_type",
)
async def create_income_type(
    body: TypeRequest,
    _: Annotated[User, Depends(require_permission(Permission.MANAGE_CONFIGURATION))],
    repo: Annotated[IncomeTypeRepository, Depends(get_income_type_repo)],
):
    return await SaveIncomeTypeCommand(repo).execute(None, body)


@income_types_router.put(
    "/income-types/{type_id}", response_model=TypeResponse, operation_id="update_income_type"
)
async def update_income_type(
    type_id: int,
    body: TypeRequest,
    _: Annotated[User, Depends(require_permission(Permission.MANAGE_CONFIGURATION))],
    repo: Annotated[IncomeTypeRepository, Depends(get_income_type_repo)],
):
    return _found(await SaveIncomeTypeCommand(repo).execute(type_id, body), "Income type")


# ── Proof states ──────────────────────────────────────────
@proof_states_router.get(
    "/proof-states", response_model=list[ProofStateResponse], operation_id="get_proof_states"
)
async def get_proof_states(
    _: Annotated[User, Depends(require_permission(Permission.READ_EVENTS))],
    repo: Annotated[ProofStateRepository, Depends(get_proof_state_repo)],
    manually_assignable_only: Annotated[bool, Query()] = False,
):
    return await GetProofStatesQuery(repo).execute(manually_assignable_only)


@proof_states_router.post(
    "/proof-states",
    response_model=ProofStateResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="create_proof_state",
)
async def create_proof_state(
    body: ProofStateRequest,
    _: Annotated[User, Depends(require_permission(Permission.MANAGE_CONFIGURATION))],
    repo: Annotated[ProofStateRepository, Depends(get_proof_state_repo)],
):
    return await SaveProofStateCommand(repo).execute(None, body)


@proof_states_router.put(
    "/proof-states/{state_id}", response_model=ProofStateResponse, operation_id="update_proof_state"
)
async def update_proof_state(
    state_id: int,
    body: ProofStateRequest,
    _: Annotated[User, Depends(require_permission(Permission.MANAGE_CONFIGURATION))],
    repo: Annotated[ProofStateRepository, Depends(get_proof_state_repo)],
):
    return _found(await SaveProofStateCommand(repo).execute(state_id, body), "Proof state")
