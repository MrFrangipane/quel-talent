import uuid
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from app.config import settings
from app.finance.api.actor import actor_of
from app.finance.application.commands.generate_expense_report import GenerateExpenseReportCommand
from app.finance.application.dto.finance_dto import (
    ExpenseReportResponse,
    GeneratedExpenseReportResponse,
    GenerateExpenseReportRequest,
)
from app.finance.application.queries.get_expense_reports import (
    GetExpenseReportPdfQuery,
    GetExpenseReportsQuery,
)
from app.finance.dependencies import (
    get_document_storage,
    get_expense_proof_repo,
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
from app.identity.dependencies import require_accountant, require_staff_or_accountant
from app.identity.domain.models.user import User
from app.shared.dependencies import get_email_sender, get_template_renderer
from app.shared.domain.services.email_sender import EmailSender
from app.shared.domain.services.template_renderer import TemplateRenderer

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
    _: Annotated[User, Depends(require_accountant)],
    proof_repo: Annotated[ExpenseProofRepository, Depends(get_expense_proof_repo)],
    report_repo: ReportRepo,
    state_repo: Annotated[ProofStateRepository, Depends(get_proof_state_repo)],
    type_repo: Annotated[ExpenseTypeRepository, Depends(get_expense_type_repo)],
    directory: Annotated[FinanceDirectory, Depends(get_finance_directory)],
    storage: Annotated[DocumentStorage, Depends(get_document_storage)],
    pdf_renderer: Annotated[ExpenseReportRenderer, Depends(get_expense_report_renderer)],
    email_sender: Annotated[EmailSender, Depends(get_email_sender)],
    template_renderer: Annotated[TemplateRenderer, Depends(get_template_renderer)],
):
    result = await GenerateExpenseReportCommand(
        proof_repo,
        report_repo,
        state_repo,
        type_repo,
        directory,
        storage,
        pdf_renderer,
        email_sender,
        template_renderer,
        settings.organization_email_address,
        settings.home_url,
        settings.logo_url,
        f"[{settings.environment_label}] " if settings.environment_label else "",
    ).execute(body.user_id, body.occurrence_id)
    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Member or occurrence not found")
    return result


@router.get(
    "/expense-reports", response_model=list[ExpenseReportResponse], operation_id="get_expense_reports"
)
async def get_expense_reports(
    _: Annotated[User, Depends(require_accountant)],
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
    current_user: Annotated[User, Depends(require_staff_or_accountant)],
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
