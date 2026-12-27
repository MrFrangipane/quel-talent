from app.mailing.application.campaign_planning import plan_campaign
from app.mailing.application.dto.mailing_dto import (
    CreateMailCampaignRequest,
    MailCampaignResponse,
    to_campaign_response,
    to_recipient_filter,
)
from app.mailing.domain.models.campaign import Campaign, Delivery
from app.mailing.domain.repositories.campaign_repository import (
    DuplicateCampaignRequest,
    MailCampaignRepository,
)
from app.mailing.domain.repositories.template_repository import MailTemplateRepository
from app.mailing.domain.services.mail_audience import MailAudience
from app.mailing.domain.services.mail_renderer import MailRenderer
from app.shared.domain.errors import BusinessRuleViolation, StateConflict

_LISTED_FAILURES = 10


async def _response(repo: MailCampaignRepository, campaign: Campaign) -> MailCampaignResponse:
    counts = await repo.count_deliveries([campaign.id])
    return to_campaign_response(campaign, counts[campaign.id])


class CreateMailCampaignCommand:
    """Renders the template for every selected attendee and queues the emails; the background sender sends
    them. Nothing is created unless the admin confirmed the current recipient count and every email can be
    written. The same `client_request_id` twice returns the first campaign."""

    def __init__(
        self,
        repo: MailCampaignRepository,
        audience: MailAudience,
        templates: MailTemplateRepository,
        renderer: MailRenderer,
    ):
        self._repo = repo
        self._audience = audience
        self._templates = templates
        self._renderer = renderer

    async def execute(
        self, body: CreateMailCampaignRequest, author_email: str
    ) -> MailCampaignResponse | None:
        existing = await self._repo.find_campaign_by_request(body.client_request_id)
        if existing is not None:
            return await _response(self._repo, existing)

        recipient_filter = to_recipient_filter(body.recipient_filter)
        plan = await plan_campaign(
            self._audience, self._templates, self._renderer, body.template_id, recipient_filter
        )
        if plan is None:
            return None
        if plan.failures:
            names = ", ".join(f.recipient.full_name for f in plan.failures[:_LISTED_FAILURES])
            more = len(plan.failures) - _LISTED_FAILURES
            raise BusinessRuleViolation(
                f"Le modèle ne peut pas être écrit pour {len(plan.failures)} destinataire(s) : {names}"
                + (f" et {more} autre(s)" if more > 0 else "")
            )
        if not plan.rendered:
            raise BusinessRuleViolation("Aucun destinataire")
        if len(plan.rendered) != body.expected_recipient_count:
            raise StateConflict(
                f"La liste des destinataires a changé : {len(plan.rendered)} au lieu de "
                f"{body.expected_recipient_count}. Vérifiez le récapitulatif avant d'envoyer."
            )

        campaign = Campaign(
            occurrence_id=recipient_filter.occurrence_id,
            template_id=plan.template.id,
            template_name=plan.template.name,
            subject_source=plan.template.subject,
            body_source=plan.template.body_html,
            recipient_filter=recipient_filter,
            created_by_email=author_email,
            client_request_id=body.client_request_id,
            deliveries=[
                Delivery(
                    attendee_id=recipient.attendee_id,
                    email=recipient.email,
                    full_name=recipient.full_name,
                    subject=mail.subject,
                    html=mail.html,
                    text=mail.text,
                )
                for recipient, mail in plan.rendered
            ],
        )
        try:
            campaign = await self._repo.create_campaign(campaign)
        except DuplicateCampaignRequest:
            # The same form was submitted twice at once: the other request created it.
            existing = await self._repo.find_campaign_by_request(body.client_request_id)
            if existing is None:
                raise StateConflict("Cette campagne est déjà en cours de création") from None
            campaign = existing
        return await _response(self._repo, campaign)


class RetryMailCampaignCommand:
    """Failed emails go back to the queue, with their attempts reset."""

    def __init__(self, repo: MailCampaignRepository):
        self._repo = repo

    async def execute(self, campaign_id: int) -> MailCampaignResponse | None:
        campaign = await self._repo.find_campaign(campaign_id)
        if campaign is None:
            return None
        campaign.reopen_for_retry()  # refuses a cancelled campaign
        if await self._repo.requeue_failed_deliveries(campaign_id):
            await self._repo.update_campaign_status(campaign)
        else:
            campaign = await self._repo.find_campaign(campaign_id)  # unchanged
        return await _response(self._repo, campaign)


class CancelMailCampaignCommand:
    """Emails not sent yet are not sent. One being sent right now still goes."""

    def __init__(self, repo: MailCampaignRepository):
        self._repo = repo

    async def execute(self, campaign_id: int) -> MailCampaignResponse | None:
        campaign = await self._repo.find_campaign(campaign_id)
        if campaign is None:
            return None
        campaign.cancel()
        await self._repo.update_campaign_status(campaign)
        await self._repo.cancel_queued_deliveries(campaign_id)
        return await _response(self._repo, campaign)
