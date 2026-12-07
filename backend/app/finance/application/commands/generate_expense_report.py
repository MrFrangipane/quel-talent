import logging
import uuid
from datetime import datetime

from app.finance.application.dto.finance_dto import GeneratedExpenseReportResponse, to_report_response
from app.finance.domain.models.expense_report import ExpenseReport, ExpenseReportDocument, ExpenseReportLine
from app.finance.domain.repositories.expense_report_repository import ExpenseReportRepository
from app.finance.domain.repositories.proof_repository import ExpenseProofRepository
from app.finance.domain.repositories.reference_repository import ExpenseTypeRepository, ProofStateRepository
from app.finance.domain.services.document_storage import DocumentStorage
from app.finance.domain.services.expense_report_renderer import ExpenseReportRenderer
from app.finance.domain.services.finance_directory import FinanceDirectory
from app.shared.domain.errors import BusinessRuleViolation
from app.shared.domain.services.email_sender import EmailAttachment, EmailMessage, EmailSender
from app.shared.domain.services.template_renderer import TemplateRenderer

_logger = logging.getLogger(__name__)


class GenerateExpenseReportCommand:
    """Build the « Note de frais » of a member for an occurrence.

    Takes every non-internal, non-deleted, unlocked proof whose state is valid for report and not yet
    paid; locks them into a new report and moves them to the "paid" state; renders the PDF; archives it
    and emails it to the organization and the member.
    """

    def __init__(
        self,
        proof_repo: ExpenseProofRepository,
        report_repo: ExpenseReportRepository,
        state_repo: ProofStateRepository,
        type_repo: ExpenseTypeRepository,
        directory: FinanceDirectory,
        storage: DocumentStorage,
        pdf_renderer: ExpenseReportRenderer,
        email_sender: EmailSender,
        template_renderer: TemplateRenderer,
        organization_email: str,
        home_url: str,
        logo_url: str,
        subject_prefix: str = "",
    ):
        self._proof_repo = proof_repo
        self._report_repo = report_repo
        self._state_repo = state_repo
        self._type_repo = type_repo
        self._directory = directory
        self._storage = storage
        self._pdf_renderer = pdf_renderer
        self._email_sender = email_sender
        self._template_renderer = template_renderer
        self._organization_email = organization_email
        self._home_url = home_url
        self._logo_url = logo_url
        self._subject_prefix = subject_prefix

    async def execute(self, user_id: uuid.UUID, occurrence_id: int) -> GeneratedExpenseReportResponse | None:
        member = await self._directory.find_member(user_id)
        label = await self._directory.find_occurrence_label(occurrence_id)
        if member is None or label is None:
            return None

        # Step 1: eligible proofs
        states = {s.id: s for s in await self._state_repo.get_all_states()}
        paid_state = next((s for s in states.values() if s.mark_as_paid), None)
        if paid_state is None:
            raise BusinessRuleViolation("Aucun état « payé » n'est configuré")
        proofs = [
            p
            for p in await self._proof_repo.find_all_expense_proofs(
                occurrence_id, user_id, include_internal=False
            )
            if not p.is_deleted
            and not p.is_locked
            and states[p.state_id].valid_for_report
            and not states[p.state_id].mark_as_paid
        ]
        if not proofs:
            raise BusinessRuleViolation(
                "Aucune dépense validée à rembourser pour ce membre et cette occurrence"
            )
        proofs.sort(key=lambda p: (p.date, p.id))

        # Step 2: report row, proofs locked and paid
        now = datetime.now()
        report = await self._report_repo.save_expense_report(
            ExpenseReport(
                user_id=user_id,
                occurrence_id=occurrence_id,
                created_at=now,
                total_amount=round(sum(p.amount for p in proofs), 2),
            )
        )
        for proof in proofs:
            proof.report_id = report.id
            proof.state_id = paid_state.id
            await self._proof_repo.save_expense_proof(proof)

        # Step 3: PDF
        departments = await self._directory.department_names()
        expense_types = {t.id: t.name for t in await self._type_repo.get_all_expense_types()}
        lines = []
        for proof in proofs:
            images = []
            for page in range(proof.file.page_count):
                image = await self._storage.read_proof_page(proof.file, page, thumbnail=False)
                images.append(image or await self._storage.missing_page_placeholder())
            lines.append(
                ExpenseReportLine(
                    date=proof.date,
                    department_name=departments.get(proof.department_id, ""),
                    expense_type_name=expense_types.get(proof.expense_type_id, ""),
                    description=proof.description,
                    amount=proof.amount,
                    comment=proof.comment,
                    page_images=images,
                )
            )
        document = ExpenseReportDocument(
            report_number=report.id,
            generated_at=now,
            member_name=member.display_name,
            event_name=label.event_name,
            occurrence_name=label.occurrence_name,
            lines=lines,
            logo=await self._storage.read_logo(),
        )
        pdf = self._pdf_renderer.render(document)
        report.pdf_filename = (
            f"Note de Frais {report.id:04d}-{label.event_name}-{label.occurrence_name}-"
            f"{member.display_name}-{now.strftime('%Y%m%d%H%M%S')}.pdf"
        )
        await self._storage.store_report(report.pdf_filename, pdf)
        report = await self._report_repo.save_expense_report(report)

        # Step 4: email
        recipients = list(dict.fromkeys([self._organization_email, member.email]))
        html = self._template_renderer.render(
            "expense-report-mail.html.j2",
            {
                "user": member,
                "report_number": report.id,
                "event_name": label.event_name,
                "occurrence_name": label.occurrence_name,
                "total_amount": document.total_amount,
                "home_url": self._home_url,
                "logo_url": self._logo_url,
            },
        )
        await self._email_sender.send(
            EmailMessage(
                subject=(
                    f"{self._subject_prefix}Note de Frais {report.id} - {member.display_name} - "
                    f"{label.event_name} {label.occurrence_name}"
                ),
                html=html,
                recipients=recipients,
                attachments=[EmailAttachment(report.pdf_filename, pdf, "application/pdf")],
            )
        )
        _logger.info("Expense report %s generated for %s (%s €)", report.id, user_id, document.total_amount)

        return GeneratedExpenseReportResponse(
            report=to_report_response(report),
            report_number=report.id,
            amount=document.total_amount,
            suggested_money_transfer_label=(
                f"NdF {report.id}: {label.event_name} {label.occurrence_name} - "
                f"{member.name} {member.surname}"
            ),
            target_emails=recipients,
        )
