from pathlib import Path
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.content.dependencies import get_content_repo
from app.departments.dependencies import get_department_budget_repo, get_department_repo
from app.erasure.dependencies import get_file_remover
from app.events.dependencies import get_edition_repo, get_event_repo
from app.finance.application.commands.generate_expense_report import GenerateExpenseReportCommand
from app.finance.application.expense_report_mailer import ExpenseReportMailer
from app.finance.dependencies import (
    get_document_storage,
    get_expense_proof_repo,
    get_expense_report_renderer,
    get_expense_report_repo,
    get_expense_type_repo,
    get_finance_directory,
    get_income_proof_repo,
    get_income_type_repo,
    get_letterhead,
    get_proof_state_repo,
)
from app.identity.dependencies import get_user_repo
from app.mailing.dependencies import (
    get_campaign_planner,
    get_mail_campaign_repo,
    get_mail_media,
    get_mail_renderer,
    get_mail_style_repo,
    get_mail_suppression_repo,
    get_mail_template_repo,
)
from app.media.application.commands.manage_media import UploadMediaCommand
from app.media.dependencies import (
    get_media_links,
    get_media_preparer,
    get_media_repo,
    get_media_storage,
    get_media_usage,
)
from app.moodboard.application.commands.manage_moodboard import (
    AddMoodboardImageCommand,
    AddMoodboardItemCommand,
)
from app.moodboard.dependencies import (
    get_board_audience,
    get_moodboard_image_preparer,
    get_moodboard_image_storage,
    get_moodboard_repo,
)
from app.moodboard.dependencies import get_edition_directory as get_moodboard_editions
from app.organizations.dependencies import get_logo_links, get_logo_storage, get_ticketing_catalog
from app.organizations.domain.models.organization import Organization
from app.planning.dependencies import (
    get_event_template_repo,
    get_mission_repo,
    get_planning_directory,
    get_task_repo,
)
from app.sandbox.application.sample_data import SampleData, SampleDataTools
from app.sandbox.infrastructure.files.pymupdf_sample_papers import PyMuPdfSamplePapers
from app.sandbox.infrastructure.files.recorded_files import RecordedFiles
from app.shared.dependencies import get_db_session, get_template_renderer
from app.shared.domain.services.unit_of_work import UnitOfWork
from app.shared.infrastructure.email.unsent_email_sender import UnsentEmailSender
from app.shared.persistence.organization_scope import enter_organization
from app.surveys.dependencies import get_survey_audience, get_survey_repo
from app.ticketing.dependencies import (
    get_attendee_assignment_repo,
    get_edition_directory,
    get_invitee_repo,
    get_team_repo,
)

Session = Annotated[AsyncSession, Depends(get_db_session)]


async def get_sandbox_files(
    documents: Annotated[object, Depends(get_document_storage)],
    media: Annotated[object, Depends(get_media_storage)],
    moodboard: Annotated[object, Depends(get_moodboard_image_storage)],
    remover: Annotated[object, Depends(get_file_remover)],
) -> RecordedFiles:
    """One per request."""
    return RecordedFiles(documents, media, moodboard, remover)


Files = Annotated[RecordedFiles, Depends(get_sandbox_files)]


async def get_sample_media_upload(
    files: Files,
    repo: Annotated[object, Depends(get_media_repo)],
    preparer: Annotated[object, Depends(get_media_preparer)],
    usage: Annotated[object, Depends(get_media_usage)],
    links: Annotated[object, Depends(get_media_links)],
) -> UploadMediaCommand:
    return UploadMediaCommand(repo, preparer, files.media, usage, links, settings.max_upload_size_bytes)


async def get_sample_moodboard_image(
    files: Files,
    repo: Annotated[object, Depends(get_moodboard_repo)],
    editions: Annotated[object, Depends(get_moodboard_editions)],
    preparer: Annotated[object, Depends(get_moodboard_image_preparer)],
    audience: Annotated[object, Depends(get_board_audience)],
) -> AddMoodboardImageCommand:
    return AddMoodboardImageCommand(
        repo, editions, preparer, files.moodboard, audience, settings.max_upload_size_bytes
    )


async def get_sample_moodboard_item(
    repo: Annotated[object, Depends(get_moodboard_repo)],
    editions: Annotated[object, Depends(get_moodboard_editions)],
    audience: Annotated[object, Depends(get_board_audience)],
) -> AddMoodboardItemCommand:
    return AddMoodboardItemCommand(repo, editions, audience)


async def get_sample_data_tools(
    files: Files,
    users: Annotated[object, Depends(get_user_repo)],
    events: Annotated[object, Depends(get_event_repo)],
    editions: Annotated[object, Depends(get_edition_repo)],
    departments: Annotated[object, Depends(get_department_repo)],
    budgets: Annotated[object, Depends(get_department_budget_repo)],
    expense_types: Annotated[object, Depends(get_expense_type_repo)],
    income_types: Annotated[object, Depends(get_income_type_repo)],
    states: Annotated[object, Depends(get_proof_state_repo)],
    expenses: Annotated[object, Depends(get_expense_proof_repo)],
    incomes: Annotated[object, Depends(get_income_proof_repo)],
    finance_directory: Annotated[object, Depends(get_finance_directory)],
    catalog: Annotated[object, Depends(get_ticketing_catalog)],
    edition_directory: Annotated[object, Depends(get_edition_directory)],
    teams: Annotated[object, Depends(get_team_repo)],
    attendees: Annotated[object, Depends(get_attendee_assignment_repo)],
    invitees: Annotated[object, Depends(get_invitee_repo)],
    surveys: Annotated[object, Depends(get_survey_repo)],
    survey_audience: Annotated[object, Depends(get_survey_audience)],
    missions: Annotated[object, Depends(get_mission_repo)],
    tasks: Annotated[object, Depends(get_task_repo)],
    event_templates: Annotated[object, Depends(get_event_template_repo)],
    planning_directory: Annotated[object, Depends(get_planning_directory)],
    contents: Annotated[object, Depends(get_content_repo)],
    mail_templates: Annotated[object, Depends(get_mail_template_repo)],
    mail_campaigns: Annotated[object, Depends(get_mail_campaign_repo)],
    mail_suppressions: Annotated[object, Depends(get_mail_suppression_repo)],
    mail_styles: Annotated[object, Depends(get_mail_style_repo)],
    mail_renderer: Annotated[object, Depends(get_mail_renderer)],
    mail_media: Annotated[object, Depends(get_mail_media)],
    mail_planner: Annotated[object, Depends(get_campaign_planner)],
    upload_media: Annotated[object, Depends(get_sample_media_upload)],
    add_moodboard_image: Annotated[object, Depends(get_sample_moodboard_image)],
    add_moodboard_item: Annotated[object, Depends(get_sample_moodboard_item)],
) -> SampleDataTools:
    return SampleDataTools(
        users=users,
        events=events,
        editions=editions,
        departments=departments,
        budgets=budgets,
        expense_types=expense_types,
        income_types=income_types,
        states=states,
        expenses=expenses,
        incomes=incomes,
        finance_directory=finance_directory,
        documents=files.documents,
        catalog=catalog,
        edition_directory=edition_directory,
        teams=teams,
        attendees=attendees,
        invitees=invitees,
        surveys=surveys,
        survey_audience=survey_audience,
        missions=missions,
        tasks=tasks,
        event_templates=event_templates,
        planning_directory=planning_directory,
        contents=contents,
        mail_templates=mail_templates,
        mail_campaigns=mail_campaigns,
        mail_suppressions=mail_suppressions,
        mail_styles=mail_styles,
        mail_renderer=mail_renderer,
        mail_media=mail_media,
        mail_planner=mail_planner,
        upload_media=upload_media,
        add_moodboard_image=add_moodboard_image,
        add_moodboard_item=add_moodboard_item,
        papers=PyMuPdfSamplePapers(Path(settings.resources_path) / "sandbox"),
        max_upload_size=settings.max_upload_size_bytes,
    )


class _SavedLater(UnitOfWork):
    """An expense report is saved as soon as it is made. Not here: the sample data is saved whole or not
    at all."""

    async def commit(self) -> None:
        return None


async def get_sample_data(
    session: Session,
    tools: Annotated[SampleDataTools, Depends(get_sample_data_tools)],
    reports: Annotated[object, Depends(get_expense_report_repo)],
    report_renderer: Annotated[object, Depends(get_expense_report_renderer)],
    logos: Annotated[object, Depends(get_logo_storage)],
    logo_links: Annotated[object, Depends(get_logo_links)],
    template_renderer: Annotated[object, Depends(get_template_renderer)],
) -> SampleData:
    async def report_command(organization: Organization) -> GenerateExpenseReportCommand:
        mailer = ExpenseReportMailer(
            UnsentEmailSender(settings.smtp_send_address),
            template_renderer,
            organization.name,
            "",
            settings.organization_url(organization.slug),
            logo_links.url(organization.logo_token),
        )
        return GenerateExpenseReportCommand(
            tools.expenses,
            reports,
            tools.states,
            tools.expense_types,
            tools.finance_directory,
            tools.documents,
            report_renderer,
            mailer,
            await get_letterhead(organization, logos),
            _SavedLater(),
        )

    return SampleData(
        tools, lambda organization: enter_organization(session, organization.id), report_command
    )
