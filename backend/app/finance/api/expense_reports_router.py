import uuid
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from app.finance.api.actor import actor_of
from app.finance.application.commands.generate_expense_report import GenerateExpenseReportCommand
from app.finance.application.commands.send_expense_report_email import SendExpenseReportEmailCommand
from app.finance.application.dto.finance_dto import (
    ExpenseReportEmailResponse,
    ExpenseReportResponse,
    GeneratedExpenseReportResponse,
    GenerateExpenseReportRequest,
)
from app.finance.application.expense_report_mailer import ExpenseReportMailer
from app.finance.application.queries.get_expense_reports import (
    GetExpenseReportPdfQuery,
    GetExpenseReportsQuery,
)
from app.finance.dependencies import (
    get_document_storage,
    get_expense_proof_repo,
    get_expense_report_mailer,
    get_expense_report_renderer,
    get_expense_report_repo,
    get_expense_type_repo,
    get_finance_directory,
    get_proof_state_repo,
)
from app.finance.domain.repositories.expense_report_repository import ExpenseReportRepository
from app.finance.domain.repositories.proof_repository import ExpenseProofRepository
from app.finance.domain.repositories.reference_repository import ExpenseTypeRepository, ProofStateRepository
from app.finance.domain.services.document_storage import DocumentStorage
from app.finance.domain.services.expense_report_renderer import ExpenseReportRenderer
from app.finance.domain.services.finance_directory import FinanceDirectory
from app.identity.dependencies import require_permission
from app.identity.domain.models.permission import Permission
from app.identity.domain.models.user import User
from app.shared.dependencies import get_unit_of_work
from app.shared.domain.services.unit_of_work import UnitOfWork

router = APIRouter()

ReportRepo = Annotated[ExpenseReportRepository, Depends(get_expense_report_repo)]


@router.post(
    "/expense-reports",
    response_model=GeneratedExpenseReportResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="generate_expense_report",
)
async def generate_expense_report(
    body: GenerateExpenseReportRequest,
    current_user: Annotated[User, Depends(require_permission(Permission.REVIEW_EXPENSES))],
    proof_repo: Annotated[ExpenseProofRepository, Depends(get_expense_proof_repo)],
    report_repo: ReportRepo,
    state_repo: Annotated[ProofStateRepository, Depends(get_proof_state_repo)],
    type_repo: Annotated[ExpenseTypeRepository, Depends(get_expense_type_repo)],
    directory: Annotated[FinanceDirectory, Depends(get_finance_directory)],
    storage: Annotated[DocumentStorage, Depends(get_document_storage)],
    pdf_renderer: Annotated[ExpenseReportRenderer, Depends(get_expense_report_renderer)],
    mailer: Annotated[ExpenseReportMailer, Depends(get_expense_report_mailer)],
    unit_of_work: Annotated[UnitOfWork, Depends(get_unit_of_work)],
):
    result = await GenerateExpenseReportCommand(
        proof_repo,
        report_repo,
        state_repo,
        type_repo,
        directory,
        storage,
        pdf_renderer,
        mailer,
        unit_of_work,
    ).execute(actor_of(current_user), body.user_id, body.occurrence_id)
    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Member or occurrence not found")
    return result


@router.post(
    "/expense-reports/{report_id}/send-email",
    response_model=ExpenseReportEmailResponse,
    operation_id="send_expense_report_email",
)
async def send_expense_report_email(
    report_id: int,
    _: Annotated[User, Depends(require_permission(Permission.REVIEW_EXPENSES))],
    report_repo: ReportRepo,
    directory: Annotated[FinanceDirectory, Depends(get_finance_directory)],
    storage: Annotated[DocumentStorage, Depends(get_document_storage)],
    mailer: Annotated[ExpenseReportMailer, Depends(get_expense_report_mailer)],
):
    """Send the report's email again, to the organization and the member."""
    result = await SendExpenseReportEmailCommand(report_repo, directory, storage, mailer).execute(report_id)
    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Expense report not found")
    return result


@router.get(
    "/expense-reports", response_model=list[ExpenseReportResponse], operation_id="get_expense_reports"
)
async def get_expense_reports(
    _: Annotated[User, Depends(require_permission(Permission.REVIEW_EXPENSES))],
    repo: ReportRepo,
    occurrence_id: Annotated[int | None, Query()] = None,
    user_id: Annotated[uuid.UUID | None, Query()] = None,
):
    return await GetExpenseReportsQuery(repo).execute(occurrence_id, user_id)


@router.get(
    "/expense-reports/{report_id}/pdf",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
    operation_id="get_expense_report_pdf",
)
async def get_expense_report_pdf(
    report_id: int,
    current_user: Annotated[User, Depends(require_permission(Permission.ACCESS_OWN_EXPENSES))],
    repo: ReportRepo,
    storage: Annotated[DocumentStorage, Depends(get_document_storage)],
):
    report_file = await GetExpenseReportPdfQuery(repo, storage).execute(actor_of(current_user), report_id)
    if report_file is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Expense report not found")
    return Response(
        content=report_file.content,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(report_file.filename)}"},
    )
