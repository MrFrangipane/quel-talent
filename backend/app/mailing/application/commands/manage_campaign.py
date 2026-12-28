from app.mailing.application.campaign_planning import CampaignPlanner
from app.mailing.application.dto.mailing_dto import (
    CreateFollowUpRequest,
    CreateMailCampaignRequest,
    MailCampaignResponse,
    to_campaign_response,
    to_recipient_filter,
)
from app.mailing.domain.models.campaign import Campaign, Delivery
from app.mailing.domain.models.recipient_filter import RecipientFilter
from app.mailing.domain.repositories.campaign_repository import (
    DuplicateCampaignRequest,
    MailCampaignRepository,
)
from app.shared.domain.errors import BusinessRuleViolation, StateConflict

_LISTED_FAILURES = 10


async def _response(repo: MailCampaignRepository, campaign: Campaign) -> MailCampaignResponse:
    counts = await repo.count_deliveries([campaign.id])
    passes = await repo.pass_numbers([campaign])
    return to_campaign_response(campaign, counts[campaign.id], passes.get(campaign.id, 1))


async def _create_campaign(
    repo: MailCampaignRepository,
    planner: CampaignPlanner,
    template_id: int,
    recipient_filter: RecipientFilter,
    expected_recipient_count: int,
    client_request_id: str,
    author_email: str,
    series_id: int | None,
) -> MailCampaignResponse | None:
    """Renders the template for every selected contact and queues the emails; the background sender sends
    them. Nothing is created unless the admin confirmed the current recipient count and every email can be
    written. The same `client_request_id` twice returns the first campaign. Who already received a series
    is checked again here, with the series locked, in the transaction that creates the campaign."""
    existing = await repo.find_campaign_by_request(client_request_id)
    if existing is not None:
        return await _response(repo, existing)

    await repo.lock_series(set(recipient_filter.not_received_series))
    plan = await planner.plan(template_id, recipient_filter)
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
    if len(plan.rendered) != expected_recipient_count:
        raise StateConflict(
            f"La liste des destinataires a changé : {len(plan.rendered)} au lieu de "
            f"{expected_recipient_count}. Vérifiez le récapitulatif avant d'envoyer."
        )

    campaign = Campaign(
        occurrence_id=recipient_filter.occurrence_id,
        template_id=plan.template.id,
        template_name=plan.template.name,
        subject_source=plan.template.subject,
        body_source=plan.template.body_mjml,
        recipient_filter=recipient_filter,
        created_by_email=author_email,
        client_request_id=client_request_id,
        series_id=series_id,
        deliveries=[
            Delivery(
                contact_key=planned.recipient.contact_key,
                attendee_id=planned.recipient.attendee_id,
                invitee_id=planned.recipient.invitee_id,
                unsubscribe_token=planned.unsubscribe_token,
                email=planned.recipient.email,
                full_name=planned.recipient.full_name,
                subject=planned.mail.subject,
                html=planned.mail.html,
                text=planned.mail.text,
            )
            for planned in plan.rendered
        ],
    )
    try:
        campaign = await repo.create_campaign(campaign)
    except DuplicateCampaignRequest:
        # The same form was submitted twice at once: the other request created it.
        existing = await repo.find_campaign_by_request(client_request_id)
        if existing is None:
            raise StateConflict("Cette campagne est déjà en cours de création") from None
        campaign = existing
    return await _response(repo, campaign)


class CreateMailCampaignCommand:
    """A first pass: a new series."""

    def __init__(self, repo: MailCampaignRepository, planner: CampaignPlanner):
        self._repo = repo
        self._planner = planner

    async def execute(
        self, body: CreateMailCampaignRequest, author_email: str
    ) -> MailCampaignResponse | None:
        return await _create_campaign(
            self._repo,
            self._planner,
            body.template_id,
            to_recipient_filter(body.recipient_filter),
            body.expected_recipient_count,
            body.client_request_id,
            author_email,
            series_id=None,
        )


async def follow_up_of(repo: MailCampaignRepository, campaign_id: int) -> Campaign | None:
    """The campaign a new pass follows. A pass sends the current version of its template."""
    campaign = await repo.find_campaign(campaign_id)
    if campaign is None:
        return None
    if campaign.template_id is None:
        raise BusinessRuleViolation(
            "Le modèle de cette campagne a été supprimé : elle ne peut plus être renvoyée"
        )
    return campaign


class CreateFollowUpCampaignCommand:
    """A new pass of a campaign's series: its template and filter, to the people who have not received the
    series yet (new invitees, new ticket holders, failed or cancelled emails)."""

    def __init__(self, repo: MailCampaignRepository, planner: CampaignPlanner):
        self._repo = repo
        self._planner = planner

    async def execute(
        self, campaign_id: int, body: CreateFollowUpRequest, author_email: str
    ) -> MailCampaignResponse | None:
        existing = await self._repo.find_campaign_by_request(body.client_request_id)
        if existing is not None:
            return await _response(self._repo, existing)
        campaign = await follow_up_of(self._repo, campaign_id)
        if campaign is None:
            return None
        assert campaign.template_id is not None
        return await _create_campaign(
            self._repo,
            self._planner,
            campaign.template_id,
            campaign.follow_up_filter(),
            body.expected_recipient_count,
            body.client_request_id,
            author_email,
            series_id=campaign.series_id,
        )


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
