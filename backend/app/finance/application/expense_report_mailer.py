import logging

from app.finance.domain.models.expense_report import EditionLabel, ExpenseReport, Member
from app.shared.domain.services.email_sender import EmailAttachment, EmailMessage, EmailSender
from app.shared.domain.services.template_renderer import TemplateRenderer

_logger = logging.getLogger(__name__)


class ExpenseReportMailer:
    """The email that carries an expense report's PDF to the treasurer and the member."""

    def __init__(
        self,
        email_sender: EmailSender,
        template_renderer: TemplateRenderer,
        organization_name: str,
        treasurer_email: str,
        home_url: str,
        logo_url: str,
        subject_prefix: str = "",
    ):
        self._email_sender = email_sender
        self._template_renderer = template_renderer
        self._organization_name = organization_name
        self._treasurer_email = treasurer_email
        self._home_url = home_url
        self._logo_url = logo_url
        self._subject_prefix = subject_prefix

    def compose(self, report: ExpenseReport, member: Member, label: EditionLabel, pdf: bytes) -> EmailMessage:
        html = self._template_renderer.render(
            "expense-report-mail.html.j2",
            {
                "user": member,
                "report_number": report.id,
                "event_name": label.event_name,
                "edition_name": label.edition_name,
                "total_amount": report.total_amount,
                "home_url": self._home_url,
                "organization_name": self._organization_name,
                "logo_url": self._logo_url,
            },
        )
        # A member imported from the legacy app may have no email until their first login.
        recipients = [email for email in (self._treasurer_email, member.email) if email]
        return EmailMessage(
            subject=(
                f"{self._subject_prefix}Note de Frais {report.id} - {member.display_name} - "
                f"{label.event_name} {label.edition_name}"
            ),
            html=html,
            recipients=list(dict.fromkeys(recipients)),
            attachments=[EmailAttachment(report.pdf_filename, pdf, "application/pdf")],
        )

    async def send(self, message: EmailMessage) -> bool:
        """False when the email could not be sent: the report itself is safe, the email can be sent again."""
        try:
            await self._email_sender.send(message)
        except Exception:
            _logger.exception("Cannot send '%s'", message.subject)
            return False
        return True
