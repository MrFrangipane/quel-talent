from functools import lru_cache
from pathlib import Path
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.departments.dependencies import get_department_repo
from app.departments.domain.repositories.department_repository import DepartmentRepository
from app.events.dependencies import get_edition_repo, get_event_repo
from app.events.domain.repositories.event_repository import EditionRepository, EventRepository
from app.finance.application.expense_report_mailer import ExpenseReportMailer
from app.finance.domain.models.expense_report import Letterhead
from app.finance.domain.repositories.expense_report_repository import ExpenseReportRepository
from app.finance.domain.repositories.proof_repository import ExpenseProofRepository, IncomeProofRepository
from app.finance.domain.repositories.reference_repository import (
    ExpenseTypeRepository,
    IncomeTypeRepository,
    ProofStateRepository,
)
from app.finance.domain.services.document_storage import DocumentStorage
from app.finance.domain.services.expense_report_renderer import ExpenseReportRenderer
from app.finance.domain.services.finance_directory import FinanceDirectory
from app.finance.infrastructure.files.local_document_storage import LocalDocumentStorage
from app.finance.infrastructure.gateways.contexts_finance_directory import ContextsFinanceDirectory
from app.finance.infrastructure.pdf.pymupdf_expense_report_renderer import PyMuPdfExpenseReportRenderer
from app.finance.infrastructure.persistence.sqlalchemy_expense_report_repository import (
    SqlAlchemyExpenseReportRepository,
)
from app.finance.infrastructure.persistence.sqlalchemy_proof_repository import (
    SqlAlchemyExpenseProofRepository,
    SqlAlchemyIncomeProofRepository,
)
from app.finance.infrastructure.persistence.sqlalchemy_reference_repository import (
    SqlAlchemyExpenseTypeRepository,
    SqlAlchemyIncomeTypeRepository,
    SqlAlchemyProofStateRepository,
)
from app.identity.dependencies import get_current_organization, get_organization_email_sender, get_user_repo
from app.identity.domain.repositories.user_repository import UserRepository
from app.organizations.dependencies import get_logo_links, get_logo_storage, get_service_accounts_repo
from app.organizations.domain.models.organization import Organization
from app.organizations.domain.repositories.service_accounts_repository import ServiceAccountsRepository
from app.organizations.domain.services.logos import LogoLinks, LogoStorage
from app.shared.dependencies import get_db_session, get_template_renderer
from app.shared.domain.services.email_sender import EmailSender
from app.shared.domain.services.template_renderer import TemplateRenderer

Session = Annotated[AsyncSession, Depends(get_db_session)]


async def get_expense_type_repo(session: Session) -> ExpenseTypeRepository:
    return SqlAlchemyExpenseTypeRepository(session)


async def get_income_type_repo(session: Session) -> IncomeTypeRepository:
    return SqlAlchemyIncomeTypeRepository(session)


async def get_proof_state_repo(session: Session) -> ProofStateRepository:
    return SqlAlchemyProofStateRepository(session)


async def get_expense_proof_repo(session: Session) -> ExpenseProofRepository:
    return SqlAlchemyExpenseProofRepository(session)


async def get_income_proof_repo(session: Session) -> IncomeProofRepository:
    return SqlAlchemyIncomeProofRepository(session)


async def get_expense_report_repo(session: Session) -> ExpenseReportRepository:
    return SqlAlchemyExpenseReportRepository(session)


async def get_finance_directory(
    user_repo: Annotated[UserRepository, Depends(get_user_repo)],
    event_repo: Annotated[EventRepository, Depends(get_event_repo)],
    edition_repo: Annotated[EditionRepository, Depends(get_edition_repo)],
    department_repo: Annotated[DepartmentRepository, Depends(get_department_repo)],
) -> FinanceDirectory:
    return ContextsFinanceDirectory(user_repo, event_repo, edition_repo, department_repo)


@lru_cache
def get_document_storage() -> DocumentStorage:
    return LocalDocumentStorage(Path(settings.upload_path), Path(settings.resources_path))


_pdf_renderer: ExpenseReportRenderer = PyMuPdfExpenseReportRenderer()


def get_expense_report_renderer() -> ExpenseReportRenderer:
    return _pdf_renderer


async def get_letterhead(
    organization: Annotated[Organization, Depends(get_current_organization)],
    logos: Annotated[LogoStorage, Depends(get_logo_storage)],
) -> Letterhead:
    logo = await logos.read(organization.logo_token) if organization.logo_token else None
    if logo is None:
        default = Path(settings.resources_path) / "images" / "logo.png"
        logo = default.read_bytes() if default.is_file() else None
    return Letterhead(organization.name, organization.color, logo)


async def get_expense_report_mailer(
    organization: Annotated[Organization, Depends(get_current_organization)],
    accounts: Annotated[ServiceAccountsRepository, Depends(get_service_accounts_repo)],
    logo_links: Annotated[LogoLinks, Depends(get_logo_links)],
    email_sender: Annotated[EmailSender, Depends(get_organization_email_sender)],
    template_renderer: Annotated[TemplateRenderer, Depends(get_template_renderer)],
) -> ExpenseReportMailer:
    return ExpenseReportMailer(
        email_sender,
        template_renderer,
        organization.name,
        (await accounts.get_accounts()).treasurer_email,
        settings.organization_url(organization.slug),
        logo_links.url(organization.logo_token),
        f"[{settings.environment_label}] " if settings.environment_label else "",
    )
