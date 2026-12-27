from app.mailing.application.dto.mailing_dto import (
    MailSuppressionRequest,
    MailSuppressionResponse,
    UnsubscribeResponse,
    to_suppression_response,
)
from app.mailing.domain.models.suppression import MailSuppression, SuppressionReason, mask_email
from app.mailing.domain.repositories.campaign_repository import MailCampaignRepository
from app.mailing.domain.repositories.suppression_repository import MailSuppressionRepository
from app.shared.domain.errors import BusinessRuleViolation
from app.shared.domain.services.rate_limiter import RateLimiter
from app.ticketing.domain.models.invitee import normalize_email
from app.ticketing.domain.services.invitee_import import is_valid_email


class _Unsubscribe:
    def __init__(
        self,
        campaigns: MailCampaignRepository,
        suppressions: MailSuppressionRepository,
        rate_limiter: RateLimiter,
    ):
        self._campaigns = campaigns
        self._suppressions = suppressions
        self._rate_limiter = rate_limiter

    async def _email_of(self, client_key: str, token: str) -> str | None:
        """None for an unknown link. Limited per client: tokens cannot be guessed, but they must not be
        tried in bulk either."""
        self._rate_limiter.check(client_key)
        delivery = await self._campaigns.find_delivery_by_unsubscribe_token(token)
        if delivery is None:
            self._rate_limiter.record_failure(client_key, "unsubscribe token")
            return None
        return normalize_email(delivery.email)


class GetUnsubscribeQuery(_Unsubscribe):
    """What the public unsubscribe page shows before the person confirms."""

    async def execute(self, client_key: str, token: str) -> UnsubscribeResponse | None:
        email = await self._email_of(client_key, token)
        if email is None:
            return None
        already = bool(await self._suppressions.find_suppressed({email}))
        return UnsubscribeResponse(email_masked=mask_email(email), unsubscribed=already)


class UnsubscribeCommand(_Unsubscribe):
    """The person stops receiving campaigns (the page's button, or a mail client's one-click). Idempotent."""

    async def execute(self, client_key: str, token: str) -> UnsubscribeResponse | None:
        email = await self._email_of(client_key, token)
        if email is None:
            return None
        await self._suppressions.add_suppression(MailSuppression(email, SuppressionReason.UNSUBSCRIBED))
        return UnsubscribeResponse(email_masked=mask_email(email), unsubscribed=True)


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

    async def execute(self, email: str) -> bool:
        return await self._suppressions.remove_suppression(normalize_email(email))
