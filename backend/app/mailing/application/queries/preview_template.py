from app.mailing.application.dto.mailing_dto import (
    MailPreviewRecipientResponse,
    MailPreviewRequest,
    MailPreviewResponse,
)
from app.mailing.domain.models.recipient import ALLOWED_VARIABLE_NAMES, example_recipient
from app.mailing.domain.services.mail_audience import MailAudience
from app.mailing.domain.services.mail_renderer import MailRenderer, MailRenderingError
from app.shared.domain.errors import BusinessRuleViolation


class PreviewMailTemplateQuery:
    """Renders a template being edited (saved or not) for one attendee of an occurrence. Template problems are
    returned, not raised, so the editor can show them while the user types."""

    def __init__(self, audience: MailAudience, renderer: MailRenderer):
        self._audience = audience
        self._renderer = renderer

    async def execute(self, body: MailPreviewRequest) -> MailPreviewResponse | None:
        audience = await self._audience.load(body.occurrence_id)
        if audience is None:
            return None
        if body.attendee_id is not None:
            recipient = audience.find(body.attendee_id)
            if recipient is None:
                raise BusinessRuleViolation("Ce participant n'est pas inscrit à cette édition")
        else:
            recipient = audience.recipients[0] if audience.recipients else None

        shown = (
            MailPreviewRecipientResponse(
                attendee_id=recipient.attendee_id, full_name=recipient.full_name, email=recipient.email
            )
            if recipient
            else None
        )
        errors = self._renderer.check(body.subject, body.body_html, ALLOWED_VARIABLE_NAMES)
        if not errors:
            variables = (recipient or example_recipient(audience.occurrence)).variables()
            try:
                mail = self._renderer.render(body.subject, body.body_html, variables)
                return MailPreviewResponse(
                    subject=mail.subject, html=mail.html, text=mail.text, errors=[], recipient=shown
                )
            except MailRenderingError as error:
                errors = [error.message]
        return MailPreviewResponse(subject="", html="", text="", errors=errors, recipient=shown)
