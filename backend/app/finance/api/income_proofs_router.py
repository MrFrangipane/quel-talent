import datetime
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
from app.finance.application.commands.submit_proof import SubmitIncomeProofCommand
from app.finance.application.commands.update_income_proof import (
    SetIncomeProofDeletedCommand,
    UpdateIncomeProofCommand,
)
from app.finance.application.dto.finance_dto import (
    IncomeProofResponse,
    ProofSubmission,
    UpdateIncomeProofRequest,
)
from app.finance.application.queries.get_proofs import (
    GetIncomeProofOriginalQuery,
    GetIncomeProofPageQuery,
    GetIncomeProofsQuery,
)
from app.finance.dependencies import (
    get_document_storage,
    get_finance_directory,
    get_income_proof_repo,
    get_income_type_repo,
)
from app.finance.domain.repositories.proof_repository import IncomeProofRepository
from app.finance.domain.repositories.reference_repository import IncomeTypeRepository
from app.finance.domain.services.document_storage import DocumentStorage
from app.finance.domain.services.finance_directory import FinanceDirectory
from app.identity.dependencies import require_permission
from app.identity.domain.models.permission import Permission
from app.identity.domain.models.user import User
from app.shared.application.money import PositiveMoney

router = APIRouter()

_NOT_FOUND = HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Income proof not found")

ProofRepo = Annotated[IncomeProofRepository, Depends(get_income_proof_repo)]


@router.post(
    "/income-proofs",
    response_model=IncomeProofResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="submit_income_proof",
)
async def submit_income_proof(
    event_id: Annotated[int, Form()],
    occurrence_id: Annotated[int, Form()],
    income_type_id: Annotated[int, Form()],
    amount: Annotated[PositiveMoney, Form()],
    date: Annotated[datetime.date, Form()],
    description: Annotated[str, Form(min_length=1, max_length=2000)],
    file: Annotated[UploadFile, File()],
    current_user: Annotated[User, Depends(require_permission(Permission.MANAGE_INCOMES))],
    repo: ProofRepo,
    type_repo: Annotated[IncomeTypeRepository, Depends(get_income_type_repo)],
    storage: Annotated[DocumentStorage, Depends(get_document_storage)],
    directory: Annotated[FinanceDirectory, Depends(get_finance_directory)],
    # None: general income (ticket sales...), part of no department's budget.
    department_id: Annotated[int | None, Form()] = None,
):
    form = ProofSubmission(
        event_id=event_id,
        occurrence_id=occurrence_id,
        department_id=department_id,
        type_id=income_type_id,
        amount=amount,
        date=date,
        description=description,
    )
    content = await file.read(settings.max_upload_size_bytes + 1)
    return await SubmitIncomeProofCommand(
        repo, type_repo, storage, directory, settings.max_upload_size_bytes
    ).execute(current_user.id, form, file.filename or "upload", content)


@router.get("/income-proofs", response_model=list[IncomeProofResponse], operation_id="get_income_proofs")
async def get_income_proofs(
    _: Annotated[User, Depends(require_permission(Permission.MANAGE_INCOMES))],
    repo: ProofRepo,
    occurrence_id: Annotated[int | None, Query()] = None,
):
    return await GetIncomeProofsQuery(repo).execute(occurrence_id)


@router.put(
    "/income-proofs/{proof_id}", response_model=IncomeProofResponse, operation_id="update_income_proof"
)
async def update_income_proof(
    proof_id: int,
    body: UpdateIncomeProofRequest,
    _: Annotated[User, Depends(require_permission(Permission.MANAGE_INCOMES))],
    repo: ProofRepo,
    type_repo: Annotated[IncomeTypeRepository, Depends(get_income_type_repo)],
    directory: Annotated[FinanceDirectory, Depends(get_finance_directory)],
):
    result = await UpdateIncomeProofCommand(repo, type_repo, directory).execute(proof_id, body)
    if result is None:
        raise _NOT_FOUND
    return result


@router.post(
    "/income-proofs/{proof_id}/mark-deleted",
    response_model=IncomeProofResponse,
    operation_id="mark_income_proof_deleted",
)
async def mark_income_proof_deleted(
    proof_id: int,
    current_user: Annotated[User, Depends(require_permission(Permission.MANAGE_INCOMES))],
    repo: ProofRepo,
):
    result = await SetIncomeProofDeletedCommand(repo).execute(actor_of(current_user), proof_id, True)
    if result is None:
        raise _NOT_FOUND
    return result


@router.post(
    "/income-proofs/{proof_id}/restore",
    response_model=IncomeProofResponse,
    operation_id="restore_income_proof",
)
async def restore_income_proof(
    proof_id: int,
    current_user: Annotated[User, Depends(require_permission(Permission.MANAGE_INCOMES))],
    repo: ProofRepo,
):
    result = await SetIncomeProofDeletedCommand(repo).execute(actor_of(current_user), proof_id, False)
    if result is None:
        raise _NOT_FOUND
    return result


@router.get(
    "/income-proofs/{proof_id}/pages/{page}",
    response_class=Response,
    responses=IMAGE_RESPONSES,
    operation_id="get_income_proof_page",
)
async def get_income_proof_page(
    proof_id: int,
    page: int,
    _: Annotated[User, Depends(require_permission(Permission.MANAGE_INCOMES))],
    repo: ProofRepo,
    storage: Annotated[DocumentStorage, Depends(get_document_storage)],
    thumbnail: Annotated[bool, Query()] = False,
):
    content = await GetIncomeProofPageQuery(repo, storage).execute(proof_id, page, thumbnail)
    if content is None:
        raise _NOT_FOUND
    return Response(content=content, media_type=image_media_type(content))


@router.get(
    "/income-proofs/{proof_id}/file",
    response_class=Response,
    responses=ORIGINAL_FILE_RESPONSES,
    operation_id="get_income_proof_file",
)
async def get_income_proof_file(
    proof_id: int,
    _: Annotated[User, Depends(require_permission(Permission.MANAGE_INCOMES))],
    repo: ProofRepo,
    storage: Annotated[DocumentStorage, Depends(get_document_storage)],
):
    result = await GetIncomeProofOriginalQuery(repo, storage).execute(proof_id)
    if result is None:
        raise _NOT_FOUND
    return original_file_response(*result)
