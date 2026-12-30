from pathlib import Path
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.content.dependencies import get_content_repo
from app.content.domain.repositories.content_repository import ContentRepository
from app.events.dependencies import get_edition_repo, get_event_repo
from app.events.domain.repositories.event_repository import EditionRepository, EventRepository
from app.identity.dependencies import get_current_organization
from app.mailing.application.campaign_planning import CampaignPlanner
from app.mailing.application.commands.process_delivery_queue import ProcessDeliveryQueueCommand
from app.mailing.domain.repositories.campaign_repository import MailCampaignRepository
from app.mailing.domain.repositories.style_repository import MailStyleRepository
from app.mailing.domain.repositories.suppression_repository import MailSuppressionRepository
from app.mailing.domain.repositories.template_repository import MailTemplateRepository
from app.mailing.domain.services.mail_audience import MailAudience
from app.mailing.domain.services.mail_media import MailMedia
from app.mailing.domain.services.mail_renderer import MailRenderer
from app.mailing.domain.services.mail_sender import MailAccount
from app.mailing.domain.services.unsubscribe_links import UnsubscribeLinks
from app.mailing.infrastructure.gateways.library_mail_media import LibraryMailMedia
from app.mailing.infrastructure.gateways.organization_mail_accounts import (
    MailAccountFactory,
    OrganizationMailAccounts,
)
from app.mailing.infrastructure.gateways.ticketing_mail_audience import TicketingMailAudience
from app.mailing.infrastructure.persistence.sqlalchemy_campaign_repository import (
    SqlAlchemyMailCampaignRepository,
)
from app.mailing.infrastructure.persistence.sqlalchemy_delivery_queue import SqlAlchemyDeliveryQueue
from app.mailing.infrastructure.persistence.sqlalchemy_style_repository import SqlAlchemyMailStyleRepository
from app.mailing.infrastructure.persistence.sqlalchemy_suppression_repository import (
    SqlAlchemyMailSuppressionRepository,
)
from app.mailing.infrastructure.persistence.sqlalchemy_template_repository import (
    SqlAlchemyMailTemplateRepository,
)
from app.mailing.infrastructure.rendering.mjml_mail_renderer import MjmlMailRenderer
from app.mailing.infrastructure.worker.delivery_worker import DeliveryWorker
from app.media.domain.services.media_links import MediaLinks
from app.media.infrastructure.persistence.sqlalchemy_media_repository import SqlAlchemyMediaRepository
from app.organizations.dependencies import get_service_accounts_repo, get_ticketing_catalog
from app.organizations.domain.models.organization import Organization
from app.organizations.domain.repositories.service_accounts_repository import ServiceAccountsRepository
from app.shared.dependencies import get_db_session, get_secret_cipher
from app.shared.domain.services.ticketing_catalog import TicketingCatalog
from app.shared.persistence.sqlalchemy_database import async_session_factory
from app.ticketing.dependencies import get_attendee_assignment_repo, get_invitee_repo, get_team_repo
from app.ticketing.domain.repositories.attendee_repository import AttendeeAssignmentRepository, TeamRepository
from app.ticketing.domain.repositories.invitee_repository import InviteeRepository


async def get_mail_template_repo(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> MailTemplateRepository:
    return SqlAlchemyMailTemplateRepository(session)


async def get_mail_campaign_repo(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> MailCampaignRepository:
    return SqlAlchemyMailCampaignRepository(session)


async def get_mail_suppression_repo(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> MailSuppressionRepository:
    return SqlAlchemyMailSuppressionRepository(session)


async def get_mail_style_repo(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> MailStyleRepository:
    return SqlAlchemyMailStyleRepository(session)


async def get_mail_media(session: Annotated[AsyncSession, Depends(get_db_session)]) -> MailMedia:
    # Built here: `app.media.dependencies` already imports this module.
    return LibraryMailMedia(SqlAlchemyMediaRepository(session), MediaLinks(settings.home_url))


async def get_mail_audience(
    event_repo: Annotated[EventRepository, Depends(get_event_repo)],
    edition_repo: Annotated[EditionRepository, Depends(get_edition_repo)],
    catalog: Annotated[TicketingCatalog, Depends(get_ticketing_catalog)],
    assignment_repo: Annotated[AttendeeAssignmentRepository, Depends(get_attendee_assignment_repo)],
    team_repo: Annotated[TeamRepository, Depends(get_team_repo)],
    invitee_repo: Annotated[InviteeRepository, Depends(get_invitee_repo)],
    content_repo: Annotated[ContentRepository, Depends(get_content_repo)],
    media: Annotated[MailMedia, Depends(get_mail_media)],
    styles: Annotated[MailStyleRepository, Depends(get_mail_style_repo)],
) -> MailAudience:
    return TicketingMailAudience(
        event_repo,
        edition_repo,
        catalog,
        assignment_repo,
        team_repo,
        invitee_repo,
        content_repo,
        media,
        styles,
    )


async def get_campaign_planner(
    audience: Annotated[MailAudience, Depends(get_mail_audience)],
    templates: Annotated[MailTemplateRepository, Depends(get_mail_template_repo)],
    campaigns: Annotated[MailCampaignRepository, Depends(get_mail_campaign_repo)],
    suppressions: Annotated[MailSuppressionRepository, Depends(get_mail_suppression_repo)],
) -> CampaignPlanner:
    return CampaignPlanner(
        audience, templates, get_mail_renderer(), campaigns, suppressions, get_unsubscribe_links()
    )


# ── Stateless adapters (module-level singletons) ──────────────

_RESOURCES = Path(settings.resources_path) / "mailing-templates"
_content_preview = (_RESOURCES / "content-preview.mjml").read_text(encoding="utf-8")

_account_factory = MailAccountFactory(settings.brevo_host, settings.smtp_send_address)

_mail_renderer: MailRenderer = MjmlMailRenderer(
    resources_folder=_RESOURCES,
    subject_prefix=f"[{settings.environment_label}] " if settings.environment_label else "",
)


async def get_mail_account(
    organization: Annotated[Organization, Depends(get_current_organization)],
    accounts: Annotated[ServiceAccountsRepository, Depends(get_service_accounts_repo)],
) -> MailAccount:
    return _account_factory.build(organization, await accounts.get_accounts())


def get_mail_renderer() -> MailRenderer:
    return _mail_renderer


def get_content_preview_template() -> str:
    return _content_preview


def get_unsubscribe_links() -> UnsubscribeLinks:
    return UnsubscribeLinks(settings.home_url)


def build_delivery_worker() -> DeliveryWorker:
    """The background sender of this process, started with the app (`app.main`)."""
    command = ProcessDeliveryQueueCommand(
        SqlAlchemyDeliveryQueue(async_session_factory),
        OrganizationMailAccounts(async_session_factory, get_secret_cipher(), _account_factory),
        settings.mailing_max_attempts,
        get_unsubscribe_links(),
    )
    return DeliveryWorker(lambda: command.execute(max_items=1), settings.mailing_send_interval_seconds)
