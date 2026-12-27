from pathlib import Path
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.events.dependencies import get_event_repo, get_occurrence_repo
from app.events.domain.repositories.event_repository import EventRepository, OccurrenceRepository
from app.mailing.domain.repositories.template_repository import MailTemplateRepository
from app.mailing.domain.services.mail_audience import MailAudience
from app.mailing.domain.services.mail_renderer import MailRenderer
from app.mailing.domain.services.mail_sender import MailSender
from app.mailing.infrastructure.brevo.brevo_mail_sender import BrevoMailSender
from app.mailing.infrastructure.console.console_mail_sender import ConsoleMailSender
from app.mailing.infrastructure.gateways.ticketing_mail_audience import TicketingMailAudience
from app.mailing.infrastructure.persistence.sqlalchemy_template_repository import (
    SqlAlchemyMailTemplateRepository,
)
from app.mailing.infrastructure.rendering.sandboxed_jinja_renderer import SandboxedJinjaRenderer
from app.shared.dependencies import get_db_session, get_ticketing_catalog
from app.shared.domain.services.ticketing_catalog import TicketingCatalog
from app.ticketing.dependencies import get_attendee_assignment_repo, get_team_repo
from app.ticketing.domain.repositories.attendee_repository import AttendeeAssignmentRepository, TeamRepository


async def get_mail_template_repo(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> MailTemplateRepository:
    return SqlAlchemyMailTemplateRepository(session)


async def get_mail_audience(
    event_repo: Annotated[EventRepository, Depends(get_event_repo)],
    occurrence_repo: Annotated[OccurrenceRepository, Depends(get_occurrence_repo)],
    catalog: Annotated[TicketingCatalog, Depends(get_ticketing_catalog)],
    assignment_repo: Annotated[AttendeeAssignmentRepository, Depends(get_attendee_assignment_repo)],
    team_repo: Annotated[TeamRepository, Depends(get_team_repo)],
) -> MailAudience:
    return TicketingMailAudience(event_repo, occurrence_repo, catalog, assignment_repo, team_repo)


# ── Stateless adapters (module-level singletons) ──────────────

_mail_sender: MailSender = (
    BrevoMailSender(settings.brevo_host, settings.brevo_api_key)
    if settings.uses_brevo
    else ConsoleMailSender()
)

_mail_renderer: MailRenderer = SandboxedJinjaRenderer(
    layout_folder=Path(settings.resources_path) / "mailing-templates",
    layout_variables={
        "app_name": settings.app_name,
        "logo_url": settings.logo_url,
        "home_url": settings.home_url,
    },
    subject_prefix=f"[{settings.environment_label}] " if settings.environment_label else "",
)


def get_mail_sender() -> MailSender:
    return _mail_sender


def get_mail_renderer() -> MailRenderer:
    return _mail_renderer
