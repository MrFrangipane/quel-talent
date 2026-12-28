import datetime
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile, status

from app.config import settings
from app.finance.api.actor import (
    IMAGE_RESPONSES,
    ORIGINAL_FILE_RESPONSES,
    actor_of,
    image_media_type,
    original_file_response,
)
from app.finance.application.commands.submit_proof import SubmitExpenseProofCommand
from app.finance.application.commands.update_expense_proof import (
    ReviewExpenseProofCommand,
    SetExpenseProofDeletedCommand,
    UpdateExpenseProofCommand,
)
from app.finance.application.dto.finance_dto import (
    ExpenseProofResponse,
    ProofSubmission,
    ReviewExpenseProofRequest,
    UpdateExpenseProofRequest,
)
from app.finance.application.queries.get_proofs import (
    GetExpenseProofOriginalQuery,
    GetExpenseProofPageQuery,
    GetExpenseProofsQuery,
)
from app.finance.dependencies import (
    get_document_storage,
    get_expense_proof_repo,
    get_expense_type_repo,
    get_finance_directory,
    get_proof_state_repo,
)
from app.finance.domain.repositories.proof_repository import ExpenseProofRepository
from app.finance.domain.repositories.reference_repository import ExpenseTypeRepository, ProofStateRepository
from app.finance.domain.services.document_storage import DocumentStorage
from app.finance.domain.services.finance_directory import FinanceDirectory
from app.identity.dependencies import require_permission
from app.identity.domain.models.permission import Permission
from app.identity.domain.models.user import User
from app.shared.application.money import PositiveMoney

router = APIRouter()

_NOT_FOUND = HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Expense proof not found")

ProofRepo = Annotated[ExpenseProofRepository, Depends(get_expense_proof_repo)]
StateRepo = Annotated[ProofStateRepository, Depends(get_proof_state_repo)]


@router.post(
    "/expense-proofs",
    response_model=ExpenseProofResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="submit_expense_proof",
)
async def submit_expense_proof(
    event_id: Annotated[int, Form()],
    occurrence_id: Annotated[int, Form()],
    department_id: Annotated[int, Form()],
    expense_type_id: Annotated[int, Form()],
    amount: Annotated[PositiveMoney, Form()],
    date: Annotated[datetime.date, Form()],
    description: Annotated[str, Form(min_length=1, max_length=2000)],
    file: Annotated[UploadFile, File()],
    current_user: Annotated[User, Depends(require_permission(Permission.SUBMIT_EXPENSES))],
    repo: ProofRepo,
    state_repo: StateRepo,
    type_repo: Annotated[ExpenseTypeRepository, Depends(get_expense_type_repo)],
    storage: Annotated[DocumentStorage, Depends(get_document_storage)],
    directory: Annotated[FinanceDirectory, Depends(get_finance_directory)],
    is_internal: Annotated[bool, Form()] = False,
):
    form = ProofSubmission(
        event_id=event_id,
        occurrence_id=occurrence_id,
        department_id=department_id,
        type_id=expense_type_id,
        amount=amount,
        date=date,
        description=description,
        is_internal=is_internal,
    )
    content = await file.read(settings.max_upload_size_bytes + 1)
    return await SubmitExpenseProofCommand(
        repo, type_repo, state_repo, storage, directory, settings.max_upload_size_bytes
    ).execute(current_user.id, form, file.filename or "upload", content)


@router.get(
    "/expense-proofs/mine", response_model=list[ExpenseProofResponse], operation_id="get_my_expense_proofs"
)
async def get_my_expense_proofs(
    current_user: Annotated[User, Depends(require_permission(Permission.SUBMIT_EXPENSES))],
    repo: ProofRepo,
    state_repo: StateRepo,
):
    return await GetExpenseProofsQuery(repo, state_repo).execute(
        None, current_user.id, include_internal=False
    )


@router.get("/expense-proofs", response_model=list[ExpenseProofResponse], operation_id="get_expense_proofs")
async def get_expense_proofs(
    _: Annotated[User, Depends(require_permission(Permission.REVIEW_EXPENSES))],
    repo: ProofRepo,
    state_repo: StateRepo,
    occurrence_id: Annotated[int | None, Query()] = None,
    user_id: Annotated[uuid.UUID | None, Query()] = None,
):
    return await GetExpenseProofsQuery(repo, state_repo).execute(occurrence_id, user_id)


@router.put(
    "/expense-proofs/{proof_id}", response_model=ExpenseProofResponse, operation_id="update_expense_proof"
)
async def update_expense_proof(
    proof_id: int,
    body: UpdateExpenseProofRequest,
    current_user: Annotated[User, Depends(require_permission(Permission.ACCESS_OWN_EXPENSES))],
    repo: ProofRepo,
    state_repo: StateRepo,
    type_repo: Annotated[ExpenseTypeRepository, Depends(get_expense_type_repo)],
    directory: Annotated[FinanceDirectory, Depends(get_finance_directory)],
):
    result = await UpdateExpenseProofCommand(repo, type_repo, state_repo, directory).execute(
        actor_of(current_user), proof_id, body
    )
    if result is None:
        raise _NOT_FOUND
    return result


@router.put(
    "/expense-proofs/{proof_id}/review",
    response_model=ExpenseProofResponse,
    operation_id="review_expense_proof",
)
async def review_expense_proof(
    proof_id: int,
    body: ReviewExpenseProofRequest,
    current_user: Annotated[User, Depends(require_permission(Permission.REVIEW_EXPENSES))],
    repo: ProofRepo,
    state_repo: StateRepo,
):
    result = await ReviewExpenseProofCommand(repo, state_repo).execute(actor_of(current_user), proof_id, body)
    if result is None:
        raise _NOT_FOUND
    return result


@router.post(
    "/expense-proofs/{proof_id}/mark-deleted",
    response_model=ExpenseProofResponse,
    operation_id="mark_expense_proof_deleted",
)
async def mark_expense_proof_deleted(
    proof_id: int,
    current_user: Annotated[User, Depends(require_permission(Permission.ACCESS_OWN_EXPENSES))],
    repo: ProofRepo,
    state_repo: StateRepo,
):
    result = await SetExpenseProofDeletedCommand(repo, state_repo).execute(
        actor_of(current_user), proof_id, True
    )
    if result is None:
        raise _NOT_FOUND
    return result


@router.post(
    "/expense-proofs/{proof_id}/restore",
    response_model=ExpenseProofResponse,
    operation_id="restore_expense_proof",
)
async def restore_expense_proof(
    proof_id: int,
    current_user: Annotated[User, Depends(require_permission(Permission.ACCESS_OWN_EXPENSES))],
    repo: ProofRepo,
    state_repo: StateRepo,
):
    result = await SetExpenseProofDeletedCommand(repo, state_repo).execute(
        actor_of(current_user), proof_id, False
    )
    if result is None:
        raise _NOT_FOUND
    return result


@router.get(
    "/expense-proofs/{proof_id}/pages/{page}",
    response_class=Response,
    responses=IMAGE_RESPONSES,
    operation_id="get_expense_proof_page",
)
async def get_expense_proof_page(
    proof_id: int,
    page: int,
    current_user: Annotated[User, Depends(require_permission(Permission.ACCESS_OWN_EXPENSES))],
    repo: ProofRepo,
    storage: Annotated[DocumentStorage, Depends(get_document_storage)],
    thumbnail: Annotated[bool, Query()] = False,
):
    content = await GetExpenseProofPageQuery(repo, storage).execute(
        actor_of(current_user), proof_id, page, thumbnail
    )
    if content is None:
        raise _NOT_FOUND
    return Response(content=content, media_type=image_media_type(content))


@router.get(
    "/expense-proofs/{proof_id}/file",
    response_class=Response,
    responses=ORIGINAL_FILE_RESPONSES,
    operation_id="get_expense_proof_file",
)
async def get_expense_proof_file(
    proof_id: int,
    current_user: Annotated[User, Depends(require_permission(Permission.ACCESS_OWN_EXPENSES))],
    repo: ProofRepo,
    storage: Annotated[DocumentStorage, Depends(get_document_storage)],
):
    result = await GetExpenseProofOriginalQuery(repo, storage).execute(actor_of(current_user), proof_id)
    if result is None:
        raise _NOT_FOUND
    return original_file_response(*result)
