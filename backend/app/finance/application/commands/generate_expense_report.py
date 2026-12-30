import logging
import uuid

from app.finance.application.dto.finance_dto import GeneratedExpenseReportResponse, to_report_response
from app.finance.application.expense_report_mailer import ExpenseReportMailer
from app.finance.domain.models.actor import Actor
from app.finance.domain.models.expense_report import (
    EditionLabel,
    ExpenseReport,
    ExpenseReportDocument,
    ExpenseReportLine,
    Letterhead,
    Member,
    proofs_to_reimburse,
    total_amount,
)
from app.finance.domain.models.proof import ExpenseProof
from app.finance.domain.models.proof_state import ProofStates
from app.finance.domain.repositories.expense_report_repository import ExpenseReportRepository
from app.finance.domain.repositories.proof_repository import ExpenseProofRepository
from app.finance.domain.repositories.reference_repository import ExpenseTypeRepository, ProofStateRepository
from app.finance.domain.services.document_storage import DocumentStorage
from app.finance.domain.services.expense_report_renderer import ExpenseReportRenderer
from app.finance.domain.services.finance_directory import FinanceDirectory
from app.shared.domain.clock import to_french_time, utc_now
from app.shared.domain.errors import NotFound, PermissionDenied
from app.shared.domain.services.unit_of_work import UnitOfWork

_logger = logging.getLogger(__name__)


class GenerateExpenseReportCommand:
    """Build the « Note de frais » of a member for an edition.

    Takes every non-internal, non-deleted, unlocked proof whose state is valid for report and not yet
    paid; locks them into a new report and moves them to the "paid" state; renders the PDF; archives it;
    saves everything, then emails it to the organization and the member. Someone else than the member
    must do it.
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
        mailer: ExpenseReportMailer,
        letterhead: Letterhead,
        unit_of_work: UnitOfWork,
    ):
        self._proof_repo = proof_repo
        self._report_repo = report_repo
        self._state_repo = state_repo
        self._type_repo = type_repo
        self._directory = directory
        self._storage = storage
        self._pdf_renderer = pdf_renderer
        self._mailer = mailer
        self._letterhead = letterhead
        self._unit_of_work = unit_of_work

    async def execute(
        self, actor: Actor, user_id: uuid.UUID, edition_id: int
    ) -> GeneratedExpenseReportResponse:
        if actor.owns(user_id):
            raise PermissionDenied(
                "Vous ne pouvez pas générer votre propre note de frais : demandez à un autre trésorier"
            )
        member = await self._directory.find_member(user_id)
        label = await self._directory.find_edition_label(edition_id)
        if member is None or label is None:
            raise NotFound("Member or edition not found")

        # Step 1: eligible proofs
        states = ProofStates(await self._state_repo.get_all_states())
        paid = states.paid
        proofs = proofs_to_reimburse(
            await self._proof_repo.find_all_expense_proofs(edition_id, user_id, include_internal=False),
            states,
        )

        # Step 2: report row, proofs locked and paid
        report = await self._report_repo.save_expense_report(
            ExpenseReport(
                user_id=user_id,
                edition_id=edition_id,
                created_at=utc_now(),
                total_amount=total_amount(proofs),
            )
        )
        for proof in proofs:
            proof.reimburse(report.id, paid)
            await self._proof_repo.save_expense_proof(proof)

        # Step 3: PDF
        pdf = self._pdf_renderer.render(await self._document(report, member, label, proofs))
        report.pdf_filename = report.pdf_name(member, label)
        await self._storage.store_report(report.pdf_filename, pdf)
        try:
            report = await self._report_repo.save_expense_report(report)
            message = self._mailer.compose(report, member, label, pdf)
        except Exception:  # the transaction is rolled back: do not keep the PDF of a cancelled report
            await self._storage.delete_report(report.pdf_filename)
            raise

        # Step 4: save, then email. An email cannot be taken back, so it only leaves once the report is
        # saved; if it fails, the report stays and the email can be sent again. When the commit itself
        # fails, nobody knows whether the database applied it: the PDF is kept in case it did.
        await self._unit_of_work.commit()
        _logger.info("Expense report %s generated for %s (%s €)", report.id, user_id, report.total_amount)
        email_sent = await self._mailer.send(message)

        return GeneratedExpenseReportResponse(
            report=to_report_response(report),
            report_number=report.id,
            amount=report.total_amount,
            suggested_money_transfer_label=report.money_transfer_label(member, label),
            target_emails=message.recipients,
            email_sent=email_sent,
        )

    async def _document(
        self, report: ExpenseReport, member: Member, label: EditionLabel, proofs: list[ExpenseProof]
    ) -> ExpenseReportDocument:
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
        return ExpenseReportDocument(
            report_number=report.id,
            generated_at=to_french_time(report.created_at),
            member_name=member.display_name,
            event_name=label.event_name,
            edition_name=label.edition_name,
            lines=lines,
            letterhead=self._letterhead,
        )
