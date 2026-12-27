from pathlib import Path

from app.config import settings
from app.mailing.domain.services.mail_renderer import MailRenderer
from app.mailing.domain.services.mail_sender import MailSender
from app.mailing.infrastructure.brevo.brevo_mail_sender import BrevoMailSender
from app.mailing.infrastructure.console.console_mail_sender import ConsoleMailSender
from app.mailing.infrastructure.rendering.sandboxed_jinja_renderer import SandboxedJinjaRenderer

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
