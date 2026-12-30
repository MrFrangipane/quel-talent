from app.identity.application.dto.identity_dto import TestEmailResponse
from app.identity.domain.repositories.user_repository import UserRepository
from app.shared.domain.services.email_sender import EmailMessage, EmailSender
from app.shared.domain.services.template_renderer import TemplateRenderer


class SendTestEmailCommand:
    """Send the test email to every active member holding at least one role."""

    def __init__(
        self,
        repo: UserRepository,
        email_sender: EmailSender,
        renderer: TemplateRenderer,
        organization_name: str,
        home_url: str,
        logo_url: str,
        subject_prefix: str = "",
    ):
        self._repo = repo
        self._email_sender = email_sender
        self._renderer = renderer
        self._organization_name = organization_name
        self._home_url = home_url
        self._logo_url = logo_url
        self._subject_prefix = subject_prefix

    async def execute(self) -> TestEmailResponse:
        recipients: list[str] = []
        for user in await self._repo.get_members():
            if not user.roles or not user.is_active:
                continue
            html = self._renderer.render(
                "test-mail.html.j2",
                {
                    "organization_name": self._organization_name,
                    "home_url": self._home_url,
                    "logo_url": self._logo_url,
                    "source_email": self._email_sender.send_address,
                    "recipient_name": user.display_name,
                },
            )
            await self._email_sender.send(
                EmailMessage(
                    subject=f"{self._subject_prefix}{self._organization_name} - Email de test",
                    html=html,
                    recipients=[user.email],
                )
            )
            recipients.append(user.email)
        return TestEmailResponse(recipients=recipients)
