import logging
from collections.abc import Callable
from datetime import datetime, timedelta

from app.mailing.domain.models.campaign import Delivery
from app.mailing.domain.repositories.delivery_queue import DeliveryQueue
from app.mailing.domain.services.mail_sender import (
    MailAccountError,
    MailAccounts,
    MailIdentity,
    MailSendingError,
    OutgoingMail,
)
from app.mailing.domain.services.unsubscribe_links import UnsubscribeLinks
from app.shared.domain.clock import utc_now

_logger = logging.getLogger(__name__)

STALE_CLAIM = timedelta(minutes=5)  # far longer than sending one email takes
ACCOUNT_PAUSE = timedelta(minutes=5)  # before trying a refused account again


class ProcessDeliveryQueueCommand:
    """Sends up to `max_items` queued emails, one at a time, each with the account of its organization. A
    failure never stops the others: the email goes back to the queue until it used `max_attempts`. When the
    account itself is refused, its organization waits `ACCOUNT_PAUSE` and the others go on. Called in a loop
    by the background sender, which keeps the same instance."""

    def __init__(
        self,
        queue: DeliveryQueue,
        accounts: MailAccounts,
        max_attempts: int,
        links: UnsubscribeLinks,
        now: Callable[[], datetime] = utc_now,
    ):
        self._queue = queue
        self._accounts = accounts
        self._max_attempts = max_attempts
        self._links = links
        self._now = now
        self._last_organization_id = 0
        self._paused_until: dict[int, datetime] = {}

    async def execute(self, max_items: int) -> int:
        """Returns how many emails were attempted."""
        released = await self._queue.release_stale_claims(STALE_CLAIM, self._max_attempts)
        if released:
            _logger.warning("%s interrupted email(s) put back in the queue", released)

        processed = 0
        while processed < max_items:
            now = self._now()
            self._paused_until = {key: until for key, until in self._paused_until.items() if until > now}
            claimed = await self._queue.claim_next(self._last_organization_id, set(self._paused_until))
            if claimed is None:
                break
            processed += 1
            self._last_organization_id = claimed.organization_id
            await self._send(claimed.organization_id, claimed.delivery)

        await self._queue.complete_finished_campaigns()
        return processed

    async def _send(self, organization_id: int, delivery: Delivery) -> None:
        try:
            account = await self._accounts.get_account(organization_id)
            await account.sender.send(self._outgoing(delivery, account.identity))
        except MailAccountError as error:
            _logger.warning("Emails of organization %s paused: %s", organization_id, error)
            self._paused_until[organization_id] = self._now() + ACCOUNT_PAUSE
            await self._queue.put_back(delivery.id, str(error))
        except Exception as error:  # whatever happens, record it and carry on
            message = str(error) if isinstance(error, MailSendingError) else f"Erreur inattendue : {error!r}"
            retry = delivery.attempts < self._max_attempts
            _logger.warning(
                "Email %s to %s failed (attempt %s): %s",
                delivery.id,
                delivery.email,
                delivery.attempts,
                message,
            )
            await self._queue.mark_failed(delivery.id, message, retry=retry)
        else:
            await self._queue.mark_sent(delivery.id)

    def _outgoing(self, delivery: Delivery, identity: MailIdentity) -> OutgoingMail:
        return OutgoingMail(
            from_email=identity.email,
            from_name=identity.name,
            to=delivery.email,
            subject=delivery.subject,
            html=delivery.html,
            text=delivery.text,
            headers=self._links.headers(delivery.unsubscribe_token) if delivery.unsubscribe_token else {},
        )
