import logging
from typing import Any

from app.mailing.domain.models.mailing import Delivery, DeliveryStatus, EmailAuthor, MailingReport
from app.mailing.domain.services.html_formatting import format_html_text_nodes
from app.mailing.domain.services.mailing_ports import (
    MailSender,
    StringTemplateEngine,
    SubscriberDirectory,
    TemplateSource,
)
from app.shared.domain.errors import BusinessRuleViolation

_logger = logging.getLogger(__name__)


class SendMailingCommand:
    """Send a template to explicit recipients (or every subscriber). Variables can be global and/or
    per recipient (e.g. a team's details, a HelloAsso order number). A failed delivery does not stop
    the campaign; the report lists every outcome."""

    def __init__(
        self,
        subscribers: SubscriberDirectory,
        templates: TemplateSource,
        engine: StringTemplateEngine,
        sender: MailSender,
    ):
        self._subscribers = subscribers
        self._templates = templates
        self._engine = engine
        self._sender = sender

    async def execute(
        self,
        author: EmailAuthor,
        template_name: str,
        recipients: list[str] | None = None,
        variables: dict[str, Any] | None = None,
        per_recipient_variables: dict[str, dict[str, Any]] | None = None,
        subscribe_recipients: bool = False,
    ) -> MailingReport:
        template = self._templates.find_template(template_name)
        if template is None:
            raise BusinessRuleViolation(f"Template '{template_name}' not found")

        if recipients is None:
            recipients = await self._subscribers.list_subscribers()
        recipients = list(dict.fromkeys(r.strip().lower() for r in recipients if r.strip()))
        if not recipients:
            raise BusinessRuleViolation("No recipients")

        if subscribe_recipients:
            for recipient in recipients:
                if not await self._subscribers.subscribe(recipient):
                    _logger.info("%s already subscribed", recipient)

        report = MailingReport(template_name=template_name)
        for recipient in recipients:
            context = {
                **(variables or {}),
                **(per_recipient_variables or {}).get(recipient, {}),
                "email": recipient,
            }
            subject = self._engine.render(template.subject, context)
            html = format_html_text_nodes(self._engine.render(template.html_body, context))
            text = self._engine.render(template.text_body, context)
            try:
                await self._sender.send(author, recipient, subject, html, text)
                report.deliveries.append(Delivery(recipient, DeliveryStatus.SENT))
                _logger.info("Email sent to %s", recipient)
            except Exception as error:  # one failure must not abort the campaign
                _logger.error("Failed to send email to %s: %s", recipient, error)
                report.deliveries.append(Delivery(recipient, DeliveryStatus.FAILED, str(error)))
        return report
