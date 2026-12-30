from app.mailing.application.dto.mailing_dto import (
    MailSuppressionRequest,
    MailSuppressionResponse,
    UnsubscribeResponse,
    to_suppression_response,
)
from app.mailing.domain.models.suppression import MailSuppression, SuppressionReason, mask_email
from app.mailing.domain.repositories.campaign_repository import MailCampaignRepository
from app.mailing.domain.repositories.suppression_repository import MailSuppressionRepository
from app.organizations.application.queries.get_public_organization import GetPublicOrganizationQuery
from app.shared.domain.errors import BusinessRuleViolation, NotFound
from app.shared.domain.services.rate_limiter import RateLimiter
from app.ticketing.domain.models.invitee import normalize_email
from app.ticketing.domain.services.invitee_import import is_valid_email


class _Unsubscribe:
    def __init__(
        self,
        campaigns: MailCampaignRepository,
        suppressions: MailSuppressionRepository,
        rate_limiter: RateLimiter,
        organization: GetPublicOrganizationQuery,
    ):
        self._campaigns = campaigns
        self._suppressions = suppressions
        self._rate_limiter = rate_limiter
        self._organization = organization

    async def _email_of(self, client_key: str, token: str) -> str:
        """Refuses an unknown link. Limited per client: tokens cannot be guessed, but they must not be
        tried in bulk either."""
        self._rate_limiter.check(client_key)
        delivery = await self._campaigns.open_unsubscribe_link(token)
        if delivery is None:
            self._rate_limiter.record_failure(client_key, "unsubscribe token")
            raise NotFound("Ce lien n'est pas valide", code="invalid_link")
        return normalize_email(delivery.email)

    async def _response(self, email: str, unsubscribed: bool) -> UnsubscribeResponse:
        return UnsubscribeResponse(
            organization=await self._organization.execute(),
            email_masked=mask_email(email),
            unsubscribed=unsubscribed,
        )


class GetUnsubscribeQuery(_Unsubscribe):
    """What the public unsubscribe page shows before the person confirms."""

    async def execute(self, client_key: str, token: str) -> UnsubscribeResponse:
        email = await self._email_of(client_key, token)
        already = bool(await self._suppressions.find_suppressed({email}))
        return await self._response(email, unsubscribed=already)


class UnsubscribeCommand(_Unsubscribe):
    """The person stops receiving campaigns (the page's button, or a mail client's one-click). Idempotent."""

    async def execute(self, client_key: str, token: str) -> UnsubscribeResponse:
        email = await self._email_of(client_key, token)
        await self._suppressions.add_suppression(MailSuppression(email, SuppressionReason.UNSUBSCRIBED))
        return await self._response(email, unsubscribed=True)


class GetMailSuppressionsQuery:
    def __init__(self, suppressions: MailSuppressionRepository):
        self._suppressions = suppressions

    async def execute(self) -> list[MailSuppressionResponse]:
        return [to_suppression_response(s) for s in await self._suppressions.get_suppressions()]


class AddMailSuppressionCommand:
    """An admin stops campaigns to an address (asked by phone, bounced address...)."""

    def __init__(self, suppressions: MailSuppressionRepository):
        self._suppressions = suppressions

    async def execute(self, body: MailSuppressionRequest) -> MailSuppressionResponse:
        email = normalize_email(body.email)
        if not is_valid_email(email):
            raise BusinessRuleViolation("Adresse email invalide")
        await self._suppressions.add_suppression(MailSuppression(email, SuppressionReason.ADMIN))
        stored = next(s for s in await self._suppressions.get_suppressions() if s.email == email)
        return to_suppression_response(stored)


class RemoveMailSuppressionCommand:
    """The person receives campaigns again (they asked an admin)."""

    def __init__(self, suppressions: MailSuppressionRepository):
        self._suppressions = suppressions

    async def execute(self, email: str) -> None:
        if not await self._suppressions.remove_suppression(normalize_email(email)):
            raise NotFound("Email not suppressed")
