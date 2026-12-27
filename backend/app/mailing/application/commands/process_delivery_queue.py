import logging
from datetime import timedelta

from app.mailing.domain.repositories.delivery_queue import DeliveryQueue
from app.mailing.domain.services.mail_sender import MailIdentity, MailSender, MailSendingError, OutgoingMail
from app.mailing.domain.services.unsubscribe_links import UnsubscribeLinks

_logger = logging.getLogger(__name__)

STALE_CLAIM = timedelta(minutes=5)  # far longer than sending one email takes


class ProcessDeliveryQueueCommand:
    """Sends up to `max_items` queued emails, one at a time. A failure never stops the others: the email goes
    back to the queue until it used `max_attempts`. Called in a loop by the background sender."""

    def __init__(
        self,
        queue: DeliveryQueue,
        sender: MailSender,
        identity: MailIdentity,
        max_attempts: int,
        links: UnsubscribeLinks,
    ):
        self._queue = queue
        self._sender = sender
        self._identity = identity
        self._max_attempts = max_attempts
        self._links = links

    async def execute(self, max_items: int) -> int:
        """Returns how many emails were attempted."""
        released = await self._queue.release_stale_claims(STALE_CLAIM, self._max_attempts)
        if released:
            _logger.warning("%s interrupted email(s) put back in the queue", released)

        processed = 0
        while processed < max_items:
            delivery = await self._queue.claim_next()
            if delivery is None:
                break
            processed += 1
            mail = OutgoingMail(
                from_email=self._identity.email,
                from_name=self._identity.name,
                to=delivery.email,
                subject=delivery.subject,
                html=delivery.html,
                text=delivery.text,
                headers=self._links.headers(delivery.unsubscribe_token) if delivery.unsubscribe_token else {},
            )
            try:
                await self._sender.send(mail)
            except Exception as error:  # whatever happens, record it and carry on
                message = (
                    str(error) if isinstance(error, MailSendingError) else f"Erreur inattendue : {error!r}"
                )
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

        await self._queue.complete_finished_campaigns()
        return processed
