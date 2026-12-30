from app.finance.application.dto.finance_dto import ExpenseReportEmailResponse
from app.finance.application.expense_report_mailer import ExpenseReportMailer
from app.finance.domain.repositories.expense_report_repository import ExpenseReportRepository
from app.finance.domain.services.document_storage import DocumentStorage
from app.finance.domain.services.finance_directory import FinanceDirectory
from app.shared.domain.errors import BusinessRuleViolation, EmailDeliveryFailed, NotFound


class SendExpenseReportEmailCommand:
    """Send the email of an existing report again, with the archived PDF."""

    def __init__(
        self,
        report_repo: ExpenseReportRepository,
        directory: FinanceDirectory,
        storage: DocumentStorage,
        mailer: ExpenseReportMailer,
    ):
        self._report_repo = report_repo
        self._directory = directory
        self._storage = storage
        self._mailer = mailer

    async def execute(self, report_id: int) -> ExpenseReportEmailResponse:
        report = await self._report_repo.find_expense_report_by_id(report_id)
        if report is None:
            raise NotFound("Expense report not found")
        member = await self._directory.find_member(report.user_id)
        label = await self._directory.find_edition_label(report.edition_id)
        if member is None or label is None:
            raise NotFound("Member or edition not found")
        pdf = await self._storage.read_report(report.pdf_filename)
        if pdf is None:
            raise BusinessRuleViolation("Le PDF de cette note de frais est introuvable")

        message = self._mailer.compose(report, member, label, pdf)
        if not await self._mailer.send(message):
            raise EmailDeliveryFailed("L'email n'a pas pu être envoyé, réessayez plus tard")
        return ExpenseReportEmailResponse(target_emails=message.recipients)
