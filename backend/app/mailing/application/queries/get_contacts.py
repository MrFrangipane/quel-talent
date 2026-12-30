from app.mailing.application.dto.mailing_dto import (
    ContactState,
    MailContactResponse,
    MailContactSeriesResponse,
    MailContactsResponse,
    MailSeriesResponse,
    to_series_response,
)
from app.mailing.domain.models.campaign import best_statuses, group_series, merge_statuses
from app.mailing.domain.models.recipient import attendee_contact_key
from app.mailing.domain.repositories.campaign_repository import MailCampaignRepository
from app.mailing.domain.repositories.suppression_repository import MailSuppressionRepository
from app.mailing.domain.services.mail_audience import MailAudience
from app.shared.domain.errors import NotFound


class GetMailSeriesQuery:
    """The campaigns of an edition, one entry per series of passes, most recent first."""

    def __init__(self, repo: MailCampaignRepository):
        self._repo = repo

    async def execute(self, edition_id: int) -> list[MailSeriesResponse]:
        campaigns = await self._repo.get_edition_campaigns(edition_id)
        return [to_series_response(series) for series in group_series(campaigns)]


class GetMailContactsQuery:
    """Everyone an edition's campaigns can reach, with what each of them received."""

    def __init__(
        self,
        audience: MailAudience,
        repo: MailCampaignRepository,
        suppressions: MailSuppressionRepository,
    ):
        self._audience = audience
        self._repo = repo
        self._suppressions = suppressions

    async def execute(self, edition_id: int) -> MailContactsResponse:
        loaded = await self._audience.load(edition_id)
        if loaded is None:
            raise NotFound("Edition not found")
        campaigns = await self._repo.get_edition_campaigns(edition_id)
        statuses = best_statuses(await self._repo.get_contact_deliveries(edition_id))
        suppressed = await self._suppressions.find_suppressed({r.email for r in loaded.recipients})

        contacts = []
        for recipient in loaded.recipients:
            by_series = merge_statuses(
                statuses.get(recipient.contact_key, {}),
                statuses.get(attendee_contact_key(recipient.attendee_id), {})
                if recipient.attendee_id
                else {},
            )
            contacts.append(
                MailContactResponse(
                    contact_key=recipient.contact_key,
                    invitee_id=recipient.invitee_id,
                    attendee_id=recipient.attendee_id,
                    full_name=recipient.full_name,
                    email=recipient.email,
                    group=recipient.group,
                    is_invited=recipient.is_invited,
                    has_ticket=recipient.has_ticket,
                    team_id=recipient.team.id if recipient.team else None,
                    team_name=recipient.team.name if recipient.team else None,
                    is_staff=recipient.is_staff,
                    options=list(recipient.options),
                    order_id=recipient.order_id,
                    ticket_email=recipient.ticket_email,
                    unsubscribed=recipient.email in suppressed,
                    series=[
                        MailContactSeriesResponse(series_id=series_id, status=status)
                        for series_id, status in sorted(by_series.items())
                    ],
                    state=ContactState(recipient.contact_state),
                    waitlist_position=recipient.waitlist_position,
                    waitlisted_at=recipient.waitlisted_at,
                    offered_at=recipient.offered_at,
                    declined_at=recipient.declined_at,
                )
            )
        contacts.sort(key=lambda c: (c.full_name.lower() or c.email, c.contact_key))
        return MailContactsResponse(
            series=[to_series_response(series) for series in group_series(campaigns)], contacts=contacts
        )
