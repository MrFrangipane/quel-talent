from collections import Counter

from app.mailing.application.campaign_planning import plan_campaign
from app.mailing.application.dto.mailing_dto import (
    MailRecipientsSummaryRequest,
    MailRecipientsSummaryResponse,
    MailRenderingFailureResponse,
    to_recipient_filter,
    to_recipient_response,
)
from app.mailing.domain.repositories.template_repository import MailTemplateRepository
from app.mailing.domain.services.mail_audience import MailAudience
from app.mailing.domain.services.mail_renderer import MailRenderer


class GetMailRecipientsSummaryQuery:
    """What the admin confirms before sending: who, how many, and who the template cannot be written for."""

    def __init__(self, audience: MailAudience, templates: MailTemplateRepository, renderer: MailRenderer):
        self._audience = audience
        self._templates = templates
        self._renderer = renderer

    async def execute(self, body: MailRecipientsSummaryRequest) -> MailRecipientsSummaryResponse | None:
        plan = await plan_campaign(
            self._audience,
            self._templates,
            self._renderer,
            body.template_id,
            to_recipient_filter(body.recipient_filter),
        )
        if plan is None:
            return None
        recipients = sorted(plan.recipients, key=lambda r: (r.first_name, r.last_name, r.attendee_id))
        per_email = Counter(r.email for r in recipients)
        return MailRecipientsSummaryResponse(
            recipient_count=len(recipients),
            shared_email_count=sum(1 for count in per_email.values() if count > 1),
            recipients=[to_recipient_response(r) for r in recipients],
            rendering_failures=[
                MailRenderingFailureResponse(
                    attendee_id=f.recipient.attendee_id, full_name=f.recipient.full_name, error=f.error
                )
                for f in plan.failures
            ],
        )
