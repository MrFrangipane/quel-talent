from collections import Counter

from app.mailing.application.campaign_planning import CampaignPlan, CampaignPlanner
from app.mailing.application.commands.manage_campaign import follow_up_of
from app.mailing.application.dto.mailing_dto import (
    MailRecipientsSummaryRequest,
    MailRecipientsSummaryResponse,
    MailRenderingFailureResponse,
    to_missing_response,
    to_recipient_filter,
    to_recipient_response,
)
from app.mailing.domain.repositories.campaign_repository import MailCampaignRepository


def to_summary_response(plan: CampaignPlan) -> MailRecipientsSummaryResponse:
    recipients = sorted(plan.recipients, key=lambda r: (r.first_name, r.last_name, r.contact_key))
    per_email = Counter(r.email for r in recipients)
    return MailRecipientsSummaryResponse(
        recipient_count=len(recipients),
        shared_email_count=sum(1 for count in per_email.values() if count > 1),
        excluded_already_received=plan.excluded_already_received,
        excluded_unsubscribed=plan.excluded_unsubscribed,
        excluded_declined=plan.excluded_declined,
        recipients=[to_recipient_response(r) for r in recipients],
        rendering_failures=[
            MailRenderingFailureResponse(
                contact_key=f.recipient.contact_key, full_name=f.recipient.full_name, error=f.error
            )
            for f in plan.failures
        ],
        missing=[to_missing_response(value, count) for value, count in plan.missing()],
    )


class GetMailRecipientsSummaryQuery:
    """What the admin confirms before sending: who, how many, and who the template cannot be written for."""

    def __init__(self, planner: CampaignPlanner):
        self._planner = planner

    async def execute(self, body: MailRecipientsSummaryRequest) -> MailRecipientsSummaryResponse | None:
        plan = await self._planner.plan(body.template_id, to_recipient_filter(body.recipient_filter))
        return to_summary_response(plan) if plan else None


class GetFollowUpSummaryQuery:
    """Who a new pass of a campaign's series would reach."""

    def __init__(self, repo: MailCampaignRepository, planner: CampaignPlanner):
        self._repo = repo
        self._planner = planner

    async def execute(self, campaign_id: int) -> MailRecipientsSummaryResponse | None:
        campaign = await follow_up_of(self._repo, campaign_id)
        if campaign is None or campaign.template_id is None:
            return None
        plan = await self._planner.plan(campaign.template_id, campaign.follow_up_filter())
        return to_summary_response(plan) if plan else None
