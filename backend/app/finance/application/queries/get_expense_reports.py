import uuid
from dataclasses import dataclass

from app.finance.application.dto.finance_dto import ExpenseReportResponse, to_report_response
from app.finance.domain.models.actor import Actor
from app.finance.domain.repositories.expense_report_repository import ExpenseReportRepository
from app.finance.domain.services.document_storage import DocumentStorage
from app.shared.domain.errors import PermissionDenied


class GetExpenseReportsQuery:
    def __init__(self, repo: ExpenseReportRepository):
        self._repo = repo

    async def execute(
        self, occurrence_id: int | None, user_id: uuid.UUID | None
    ) -> list[ExpenseReportResponse]:
        return [
            to_report_response(r) for r in await self._repo.find_all_expense_reports(occurrence_id, user_id)
        ]


@dataclass(frozen=True)
class ReportFile:
    filename: str
    content: bytes


class GetExpenseReportPdfQuery:
    def __init__(self, repo: ExpenseReportRepository, storage: DocumentStorage):
        self._repo = repo
        self._storage = storage

    async def execute(self, actor: Actor, report_id: int) -> ReportFile | None:
        report = await self._repo.find_expense_report_by_id(report_id)
        if report is None:
            return None
        if not actor.can_edit(report.user_id):
            raise PermissionDenied("Note de frais d'un autre membre")
        content = await self._storage.read_report(report.pdf_filename)
        return ReportFile(report.pdf_filename, content) if content else None
