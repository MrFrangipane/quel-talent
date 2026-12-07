from pathlib import Path

from app.config import settings
from app.mailing.domain.services.mailing_ports import MailSender, SubscriberDirectory
from app.mailing.infrastructure.brevo.brevo_gateway import BrevoGateway
from app.mailing.infrastructure.files.file_mailing_adapters import DryRunMailSender


def get_brevo_gateway() -> BrevoGateway:
    if not settings.brevo_api_key:
        raise SystemExit("BREVO_API_KEY is not configured")
    return BrevoGateway(settings.brevo_host, settings.brevo_api_key)


def get_mailing_adapters(dry_run: bool, dry_run_folder: Path) -> tuple[SubscriberDirectory, MailSender]:
    gateway = get_brevo_gateway()
    return gateway, DryRunMailSender(dry_run_folder) if dry_run else gateway
